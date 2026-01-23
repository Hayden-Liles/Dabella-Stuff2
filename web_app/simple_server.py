"""
Simple Territory Editor - No Parcel Data Required
Works anywhere in Idaho - just draw territories and track runs
"""
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import geopandas as gpd
import pandas as pd
import json
from pathlib import Path
from shapely.geometry import shape
import os
from datetime import datetime, timezone, timedelta

app = Flask(__name__, static_folder='dist', static_url_path='')
CORS(app)

# Paths
# Use DATA_DIR environment variable if available (for Railway volumes), otherwise use local path
DATA_DIR = os.environ.get("DATA_DIR")
if DATA_DIR:
    BASE_DIR = Path(DATA_DIR)
else:
    BASE_DIR = Path(__file__).parent.parent
REGION_NAME = os.environ.get("TERRITORY_REGION", "idaho")  # default region
REGION_DIR = BASE_DIR / "regions" / REGION_NAME

# Only need to track territories, no homes/parcels
TERRITORIES_PATH = REGION_DIR / "territories.geojson"
REGIONS_PATH = REGION_DIR / "regions.geojson"

# Global data
territories_gdf = None
regions_gdf = None


def _normalize_last_run_at(val):
    """Normalize last_run_at values so Flask can JSON-encode them safely."""
    try:
        import pandas as pd
        from pandas import Timestamp
    except Exception:
        pd = None
        Timestamp = datetime

    if val is None:
        return None

    # Handle pandas NaT / NaN
    if pd is not None and pd.isna(val):
        return None

    # pandas Timestamp or datetime
    if isinstance(val, (datetime,)):
        dt = val
    else:
        try:
            dt = val.to_pydatetime() if hasattr(val, "to_pydatetime") else None
        except Exception:
            dt = None

    if dt is not None:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat()

    # Fallback: stringify
    return str(val)


def load_data():
    """Load territories and regions from disk"""
    global territories_gdf, regions_gdf
    
    # Ensure region directory exists
    REGION_DIR.mkdir(parents=True, exist_ok=True)
    
    if TERRITORIES_PATH.exists():
        territories_gdf = gpd.read_file(TERRITORIES_PATH)
        territories_gdf = territories_gdf.to_crs(epsg=4326)
        
        # Debug: Print columns to see what's available
        print(f"Columns in loaded GeoJSON: {list(territories_gdf.columns)}")
        if len(territories_gdf) > 0:
            print(f"First row data: {dict(territories_gdf.iloc[0])}")
        
        # When loading from GeoJSON, the territory_id might be missing
        # Recreate it from the name (which is the 4-digit number)
        if 'territory_id' not in territories_gdf.columns or territories_gdf['territory_id'].isna().all():
            # Try to get from id property if it exists
            if 'id' in territories_gdf.columns:
                print("Copying 'id' column to 'territory_id'")
                territories_gdf['territory_id'] = territories_gdf['id']
            else:
                # Recreate from name (e.g., '0001' -> 'T0001')
                print("Recreating territory_id from name")
                territories_gdf['territory_id'] = 'T' + territories_gdf['name'].astype(str)
        
        # Ensure expected columns exist
        for col in ['territory_id', 'name', 'color', 'last_run_at', 'last_run_by', 'run_history']:
            if col not in territories_gdf.columns:
                if col == 'run_history':
                    territories_gdf[col] = territories_gdf.apply(lambda x: '[]', axis=1)
                else:
                    territories_gdf[col] = None
        
        print(f"Loaded {len(territories_gdf)} territories from {REGION_NAME}")
        if len(territories_gdf) > 0:
            print(f"Sample territory_id: {territories_gdf.iloc[0]['territory_id']}")
    else:
        territories_gdf = gpd.GeoDataFrame(
            columns=['territory_id', 'name', 'color', 'last_run_at', 'last_run_by', 'run_history', 'geometry'],
            crs='EPSG:4326'
        )
        print(f"No existing territories found for {REGION_NAME}")
    
    if REGIONS_PATH.exists():
        regions_gdf = gpd.read_file(REGIONS_PATH)
        regions_gdf = regions_gdf.to_crs(epsg=4326)
        
        # Ensure region_id is populated
        if 'region_id' not in regions_gdf.columns or regions_gdf['region_id'].isna().all():
            if 'id' in regions_gdf.columns:
                regions_gdf['region_id'] = regions_gdf['id']
        
        # Ensure expected columns exist
        for col in ['region_id', 'name', 'color']:
            if col not in regions_gdf.columns:
                regions_gdf[col] = None
        print(f"Loaded {len(regions_gdf)} regions from {REGION_NAME}")
    else:
        regions_gdf = gpd.GeoDataFrame(
            columns=['region_id', 'name', 'color', 'geometry'],
            crs='EPSG:4326'
        )
        print(f"No existing regions found for {REGION_NAME}")


@app.route('/')
def index():
    """Serve the Vue app"""
    return send_from_directory(app.static_folder, 'googlemaps.html')

@app.route('/print-google')
def print_google():
    """Serve the Google Maps print page"""
    return send_from_directory(app.static_folder, 'print-google.html')


@app.route('/api/backup/territories')
def backup_territories():
    """Download territories.geojson as a file for backup"""
    if TERRITORIES_PATH.exists():
        return send_from_directory(
            TERRITORIES_PATH.parent,
            TERRITORIES_PATH.name,
            as_attachment=True,
            download_name=f'territories_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.geojson'
        )
    return jsonify({'error': 'No territories file found'}), 404


@app.route('/api/region/bounds')
def get_region_bounds():
    """Get bounding box - defaults to Idaho"""
    # Idaho approximate bounds
    return jsonify({
        'bounds': [[42.0, -117.2], [49.0, -111.0]]  # [[south, west], [north, east]]
    })


@app.route('/api/territories/<territory_id>/geo')
def get_territory_geo(territory_id):
    """Return a single territory as GeoJSON Feature"""
    global territories_gdf
    if territories_gdf is None or len(territories_gdf) == 0:
        return jsonify({'error': 'No territories available'}), 404
    row_series = territories_gdf[territories_gdf['territory_id'] == territory_id]
    if len(row_series) == 0:
        return jsonify({'error': 'Territory not found'}), 404
    row = row_series.iloc[0]
    feature = {
        'type': 'Feature',
        'geometry': json.loads(gpd.GeoSeries([row.geometry]).to_json())['features'][0]['geometry'],
        'properties': {
            'id': row['territory_id'],
            'name': row['name'],
            'color': row.get('color'),
            'last_run_at': _normalize_last_run_at(row.get('last_run_at')),
            'last_run_by': (None if pd.isna(row.get('last_run_by')) else row.get('last_run_by'))
        }
    }
    return jsonify(feature)


@app.route('/api/territories')
def get_territories():
    """Get all territories"""
    global territories_gdf
    if territories_gdf is None:
        territories_gdf = gpd.GeoDataFrame(
            columns=['territory_id', 'name', 'color', 'last_run_at', 'last_run_by', 'run_history', 'geometry'],
            crs='EPSG:4326'
        )
    if len(territories_gdf) == 0:
        return jsonify({
            'type': 'FeatureCollection',
            'features': []
        })
    
    features = []
    
    def _compute_color(last_run_at_str: str):
        # Red if ran in last 2 months, else gray
        try:
            if pd.isna(last_run_at_str) or last_run_at_str in (None, ''):
                return '#0373fc'
            run_dt = pd.to_datetime(last_run_at_str, utc=True, errors='coerce')
            if pd.isna(run_dt):
                return '#0373fc'
            now = datetime.now(timezone.utc)
            if (now - run_dt) <= timedelta(days=60):
                return '#FF0000'
            return '#0373fc'
        except Exception:
            return '#0373fc'
    
    for idx, row in territories_gdf.iterrows():
        computed_color = _compute_color(row.get('last_run_at'))
        features.append({
            'type': 'Feature',
            'geometry': json.loads(gpd.GeoSeries([row.geometry]).to_json())['features'][0]['geometry'],
            'properties': {
                'id': row['territory_id'],
                'name': row['name'],
                'color': computed_color,
                'last_run_at': _normalize_last_run_at(row.get('last_run_at')),
                'last_run_by': (None if pd.isna(row.get('last_run_by')) else row.get('last_run_by'))
            }
        })
    
    return jsonify({
        'type': 'FeatureCollection',
        'features': features
    })


@app.route('/api/territories', methods=['POST'])
def create_territory():
    """Create a new territory"""
    global territories_gdf
    
    data = request.json
    color = data.get('color', '#0373fc')
    last_run_at = data.get('last_run_at')
    last_run_by = data.get('last_run_by')
    geometry_data = data['geometry']
    
    # Generate next available territory ID on the server
    # This prevents duplicate IDs when multiple users draw at the same time
    existing_ids = set()
    if territories_gdf is not None and len(territories_gdf) > 0:
        for tid in territories_gdf['territory_id'].dropna():
            existing_ids.add(str(tid))
    
    # Find the next available number
    next_num = 1
    while f'T{next_num:04d}' in existing_ids:
        next_num += 1
    territory_id = f'T{next_num:04d}'
    
    # Generate name based on the territory number, or use provided custom name
    name = data.get('name') or f'{next_num:04d}'
    
    # Create polygon from GeoJSON
    polygon = shape(geometry_data)
    
    # Create territory
    new_territory = gpd.GeoDataFrame(
        [{
            'territory_id': territory_id,
            'name': name,
            'color': color,
            'last_run_at': last_run_at,
            'last_run_by': last_run_by,
            'run_history': '[]',
            'geometry': polygon
        }],
        crs='EPSG:4326'
    )
    
    territories_gdf = gpd.GeoDataFrame(
        pd.concat([territories_gdf, new_territory], ignore_index=True),
        crs='EPSG:4326'
    ) if len(territories_gdf) > 0 else new_territory
    
    # Ensure territory_id is string type before saving
    territories_gdf['territory_id'] = territories_gdf['territory_id'].astype(str)
    
    # Save territories
    territories_gdf.to_file(TERRITORIES_PATH, driver='GeoJSON')
    
    return jsonify({
        'success': True,
        'territory': {
            'id': territory_id,
            'name': name,
            'color': color,
            'last_run_at': last_run_at,
            'last_run_by': last_run_by
        }
    })


@app.route('/api/territories/<territory_id>/history')
def get_territory_history(territory_id):
    """Get run history for a territory"""
    global territories_gdf
    
    if territories_gdf is None or len(territories_gdf) == 0:
        return jsonify({'error': 'No territories available'}), 404
    
    mask = territories_gdf['territory_id'] == territory_id
    if mask.sum() == 0:
        return jsonify({'error': 'Territory not found'}), 404
    
    row = territories_gdf.loc[mask].iloc[0]
    
    # Get run history (stored as JSON string)
    history_str = row.get('run_history', '[]')
    if pd.isna(history_str) or history_str in (None, ''):
        history = []
    else:
        try:
            history = json.loads(history_str) if isinstance(history_str, str) else history_str
        except:
            history = []
    
    return jsonify({
        'success': True,
        'territory_id': territory_id,
        'name': row['name'],
        'history': history
    })


@app.route('/api/territories/<territory_id>/history/<int:history_index>', methods=['DELETE'])
def delete_history_entry(territory_id, history_index):
    """Delete a specific run history entry (only if within last 3 days)"""
    global territories_gdf
    
    if territories_gdf is None or len(territories_gdf) == 0:
        return jsonify({'success': False, 'error': 'No territories available'}), 404
    
    mask = territories_gdf['territory_id'] == territory_id
    if mask.sum() == 0:
        return jsonify({'success': False, 'error': 'Territory not found'}), 404
    
    # Get existing history
    history_str = territories_gdf.loc[mask, 'run_history'].iloc[0]
    if pd.isna(history_str) or history_str in (None, ''):
        history = []
    else:
        try:
            history = json.loads(history_str) if isinstance(history_str, str) else history_str
        except:
            history = []
    
    # Validate index
    if history_index < 0 or history_index >= len(history):
        return jsonify({'success': False, 'error': 'Invalid history index'}), 400
    
    # Check if entry is within last 3 days
    entry = history[history_index]
    try:
        run_dt = pd.to_datetime(entry['ran_at'], utc=True, errors='coerce')
        if pd.isna(run_dt):
            return jsonify({'success': False, 'error': 'Invalid date in history entry'}), 400
        
        now = datetime.now(timezone.utc)
        days_ago = (now - run_dt).total_seconds() / 86400
        
        if days_ago > 3:
            return jsonify({'success': False, 'error': 'Can only delete entries from the last 3 days'}), 403
    except Exception as e:
        return jsonify({'success': False, 'error': f'Date validation error: {str(e)}'}), 400
    
    # Remove the entry
    history.pop(history_index)
    
    # Update the history
    territories_gdf.loc[mask, 'run_history'] = json.dumps(history)
    
    # Update last_run_at and last_run_by to the most recent entry
    if len(history) > 0:
        # Sort by date to get most recent
        sorted_history = sorted(history, key=lambda x: x['ran_at'], reverse=True)
        territories_gdf.loc[mask, 'last_run_at'] = sorted_history[0]['ran_at']
        territories_gdf.loc[mask, 'last_run_by'] = sorted_history[0]['ran_by']
    else:
        # No history left
        territories_gdf.loc[mask, 'last_run_at'] = None
        territories_gdf.loc[mask, 'last_run_by'] = None
    
    # Ensure territory_id is string type before saving
    territories_gdf['territory_id'] = territories_gdf['territory_id'].astype(str)
    
    # Save
    territories_gdf.to_file(TERRITORIES_PATH, driver='GeoJSON')
    
    return jsonify({
        'success': True,
        'message': 'History entry deleted successfully'
    })


@app.route('/api/territories/<territory_id>/run', methods=['POST'])
def mark_territory_run(territory_id):
    """Update a territory's last run metadata"""
    global territories_gdf
    
    if territories_gdf is None or len(territories_gdf) == 0:
        return jsonify({
            'success': False,
            'error': 'No territories available.'
        }), 404
    
    data = request.json or {}
    ran_by = data.get('ran_by')
    ran_at_str = data.get('ran_at')
    
    if not ran_at_str:
        ran_at_str = datetime.now(timezone.utc).isoformat()
    
    if ran_by is None or str(ran_by).strip() == '':
        return jsonify({'success': False, 'error': '"ran_by" is required'}), 400
    
    # Locate the territory
    mask = territories_gdf['territory_id'] == territory_id
    if mask.sum() == 0:
        return jsonify({'success': False, 'error': 'Territory not found'}), 404
    
    # Ensure columns exist
    for col in ['last_run_at', 'last_run_by', 'run_history']:
        if col not in territories_gdf.columns:
            if col == 'run_history':
                territories_gdf[col] = territories_gdf.apply(lambda x: '[]', axis=1)
            else:
                territories_gdf[col] = None
    
    # Get existing history
    history_str = territories_gdf.loc[mask, 'run_history'].iloc[0]
    if pd.isna(history_str) or history_str in (None, ''):
        history = []
    else:
        try:
            history = json.loads(history_str) if isinstance(history_str, str) else history_str
        except:
            history = []
    
    # Add new run to history
    history.append({
        'ran_at': ran_at_str,
        'ran_by': ran_by
    })
    
    # Update both last_run fields and history
    territories_gdf.loc[mask, 'last_run_at'] = ran_at_str
    territories_gdf.loc[mask, 'last_run_by'] = ran_by
    territories_gdf.loc[mask, 'run_history'] = json.dumps(history)
    
    # Ensure territory_id is string type before saving
    territories_gdf['territory_id'] = territories_gdf['territory_id'].astype(str)
    
    # Persist
    territories_gdf.to_file(TERRITORIES_PATH, driver='GeoJSON')
    
    # Respond with updated record
    row = territories_gdf.loc[mask].iloc[0]
    
    def _compute_color(last_run_at_str: str):
        try:
            if pd.isna(last_run_at_str) or last_run_at_str in (None, ''):
                return '#0373fc'
            run_dt = pd.to_datetime(last_run_at_str, utc=True, errors='coerce')
            if pd.isna(run_dt):
                return '#0373fc'
            now = datetime.now(timezone.utc)
            return '#FF0000' if (now - run_dt) <= timedelta(days=60) else '#0373fc'
        except Exception:
            return '#0373fc'
    
    return jsonify({
        'success': True,
        'territory': {
            'id': row['territory_id'],
            'name': row['name'],
            'color': _compute_color(row.get('last_run_at')),
            'last_run_at': _normalize_last_run_at(row.get('last_run_at')),
            'last_run_by': (None if pd.isna(row.get('last_run_by')) else row.get('last_run_by'))
        }
    })


@app.route('/api/territories/<territory_id>', methods=['DELETE'])
def delete_territory(territory_id):
    """Delete a territory"""
    global territories_gdf
    
    # Remove territory
    territories_gdf = territories_gdf[territories_gdf['territory_id'] != territory_id]
    
    # Save
    if len(territories_gdf) > 0:
        # Ensure territory_id is string type before saving
        territories_gdf['territory_id'] = territories_gdf['territory_id'].astype(str)
        territories_gdf.to_file(TERRITORIES_PATH, driver='GeoJSON')
    elif TERRITORIES_PATH.exists():
        TERRITORIES_PATH.unlink()
    
    return jsonify({'success': True})


@app.route('/api/homes/all')
def get_homes_all():
    """Return empty homes collection - no parcel data in simple server"""
    chunk = request.args.get('chunk', 0, type=int)
    return jsonify({
        'type': 'FeatureCollection',
        'features': [],
        'chunk': chunk,
        'total': 0,
        'hasMore': False
    })


@app.route('/api/statistics')
def get_statistics():
    """Get territory statistics"""
    global territories_gdf
    
    territory_stats = []
    
    if territories_gdf is not None and len(territories_gdf) > 0:
        def _compute_color(last_run_at_str: str):
            try:
                if pd.isna(last_run_at_str) or last_run_at_str in (None, ''):
                    return '#0373fc'
                run_dt = pd.to_datetime(last_run_at_str, utc=True, errors='coerce')
                if pd.isna(run_dt):
                    return '#0373fc'
                now = datetime.now(timezone.utc)
                return '#FF0000' if (now - run_dt) <= timedelta(days=60) else '#0373fc'
            except Exception:
                return '#0373fc'
        
        for idx, territory in territories_gdf.iterrows():
            tid = territory['territory_id']
            territory_stats.append({
                'id': tid,
                'name': territory['name'],
                'color': _compute_color(territory.get('last_run_at')),
                'last_run_at': _normalize_last_run_at(territory.get('last_run_at')),
                'last_run_by': (None if pd.isna(territory.get('last_run_by')) else territory.get('last_run_by'))
            })
    
    return jsonify({
        'total_territories': len(territory_stats),
        'territories': territory_stats
    })


# REGIONS API ENDPOINTS

@app.route('/api/regions')
def get_regions():
    """Get all regions"""
    global regions_gdf
    if regions_gdf is None:
        regions_gdf = gpd.GeoDataFrame(
            columns=['region_id', 'name', 'color', 'geometry'],
            crs='EPSG:4326'
        )
    if len(regions_gdf) == 0:
        return jsonify({
            'type': 'FeatureCollection',
            'features': []
        })
    
    features = []
    for idx, row in regions_gdf.iterrows():
        features.append({
            'type': 'Feature',
            'geometry': json.loads(gpd.GeoSeries([row.geometry]).to_json())['features'][0]['geometry'],
            'properties': {
                'id': row['region_id'],
                'name': row['name'],
                'color': row.get('color', '#e67e22')
            }
        })
    
    return jsonify({
        'type': 'FeatureCollection',
        'features': features
    })


@app.route('/api/regions', methods=['POST'])
def create_region():
    """Create a new region"""
    global regions_gdf
    
    data = request.json
    region_id = data['region_id']
    name = data['name']
    color = data.get('color', '#e67e22')
    geometry_data = data['geometry']
    
    # Create polygon from GeoJSON
    polygon = shape(geometry_data)
    
    # Create region
    new_region = gpd.GeoDataFrame(
        [{
            'region_id': region_id,
            'name': name,
            'color': color,
            'geometry': polygon
        }],
        crs='EPSG:4326'
    )
    
    regions_gdf = gpd.GeoDataFrame(
        pd.concat([regions_gdf, new_region], ignore_index=True),
        crs='EPSG:4326'
    ) if len(regions_gdf) > 0 else new_region
    
    # Ensure region_id is string type before saving
    regions_gdf['region_id'] = regions_gdf['region_id'].astype(str)
    
    # Save regions
    regions_gdf.to_file(REGIONS_PATH, driver='GeoJSON')
    
    return jsonify({
        'success': True,
        'region': {
            'id': region_id,
            'name': name,
            'color': color
        }
    })


@app.route('/api/regions/<region_id>', methods=['DELETE'])
def delete_region(region_id):
    """Delete a region"""
    global regions_gdf
    
    # Remove region
    regions_gdf = regions_gdf[regions_gdf['region_id'] != region_id]
    
    # Save
    if len(regions_gdf) > 0:
        regions_gdf.to_file(REGIONS_PATH, driver='GeoJSON')
    elif REGIONS_PATH.exists():
        REGIONS_PATH.unlink()
    
    return jsonify({'success': True})


if __name__ == '__main__':
    print("Starting Simple Territory Editor Server...")
    print(f"Region: {REGION_NAME}")
    print(f"Data directory: {BASE_DIR}")
    print(f"Territories file: {TERRITORIES_PATH}")
    print(f"Regions file: {REGIONS_PATH}")
    load_data()
    
    # Get port from environment variable (Railway provides this)
    port = int(os.environ.get('PORT', 5001))
    
    print("\n" + "="*50)
    print(f"Server ready on port {port}!")
    print("="*50 + "\n")
    app.run(debug=False, port=port, host='0.0.0.0')
