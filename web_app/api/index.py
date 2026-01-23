"""
Vercel Serverless Function for Territory Editor
"""
from flask import Flask, jsonify, request
from flask_cors import CORS
import geopandas as gpd
import pandas as pd
import json
from pathlib import Path
from shapely.geometry import shape
import os
from datetime import datetime, timezone, timedelta

app = Flask(__name__)
CORS(app)

# Paths - adjusted for Vercel
BASE_DIR = Path(__file__).parent.parent.parent
REGION_NAME = os.environ.get("TERRITORY_REGION", "idaho")
REGION_DIR = BASE_DIR / "regions" / REGION_NAME

TERRITORIES_PATH = REGION_DIR / "territories.geojson"
REGIONS_PATH = REGION_DIR / "regions.geojson"

# Global data
territories_gdf = None
regions_gdf = None


def _normalize_last_run_at(val):
    """Normalize last_run_at values so Flask can JSON-encode them safely."""
    if val is None:
        return None
    if pd.isna(val):
        return None
    if isinstance(val, datetime):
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
    return str(val)


def load_data():
    """Load territories and regions from disk"""
    global territories_gdf, regions_gdf
    
    REGION_DIR.mkdir(parents=True, exist_ok=True)
    
    if TERRITORIES_PATH.exists():
        territories_gdf = gpd.read_file(TERRITORIES_PATH)
        territories_gdf = territories_gdf.to_crs(epsg=4326)
        for col in ['territory_id', 'name', 'color', 'last_run_at', 'last_run_by']:
            if col not in territories_gdf.columns:
                territories_gdf[col] = None
    else:
        territories_gdf = gpd.GeoDataFrame(
            columns=['territory_id', 'name', 'color', 'last_run_at', 'last_run_by', 'geometry'],
            crs='EPSG:4326'
        )
    
    if REGIONS_PATH.exists():
        regions_gdf = gpd.read_file(REGIONS_PATH)
        regions_gdf = regions_gdf.to_crs(epsg=4326)
        for col in ['region_id', 'name', 'color']:
            if col not in regions_gdf.columns:
                regions_gdf[col] = None
    else:
        regions_gdf = gpd.GeoDataFrame(
            columns=['region_id', 'name', 'color', 'geometry'],
            crs='EPSG:4326'
        )


def _compute_color(last_run_at_str):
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


@app.route('/api/region/bounds')
def get_region_bounds():
    return jsonify({'bounds': [[42.0, -117.2], [49.0, -111.0]]})


@app.route('/api/territories/<territory_id>/geo')
def get_territory_geo(territory_id):
    global territories_gdf
    load_data()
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


@app.route('/api/territories', methods=['GET'])
def get_territories():
    global territories_gdf
    load_data()
    if territories_gdf is None or len(territories_gdf) == 0:
        return jsonify({'type': 'FeatureCollection', 'features': []})
    
    features = []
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
    
    return jsonify({'type': 'FeatureCollection', 'features': features})


@app.route('/api/territories', methods=['POST'])
def create_territory():
    global territories_gdf
    load_data()
    
    data = request.json
    color = data.get('color', '#0373fc')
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
    
    polygon = shape(geometry_data)
    new_territory = gpd.GeoDataFrame(
        [{'territory_id': territory_id, 'name': name, 'color': color,
          'last_run_at': None, 'last_run_by': None, 'geometry': polygon}],
        crs='EPSG:4326'
    )
    
    territories_gdf = gpd.GeoDataFrame(
        pd.concat([territories_gdf, new_territory], ignore_index=True),
        crs='EPSG:4326'
    ) if len(territories_gdf) > 0 else new_territory
    
    territories_gdf.to_file(TERRITORIES_PATH, driver='GeoJSON')
    
    return jsonify({'success': True, 'territory': {'id': territory_id, 'name': name, 'color': color}})


@app.route('/api/territories/<territory_id>/run', methods=['POST'])
def mark_territory_run(territory_id):
    global territories_gdf
    load_data()
    
    if territories_gdf is None or len(territories_gdf) == 0:
        return jsonify({'success': False, 'error': 'No territories available.'}), 404
    
    data = request.json or {}
    ran_by = data.get('ran_by')
    ran_at_str = data.get('ran_at', datetime.now(timezone.utc).isoformat())
    
    if not ran_by or str(ran_by).strip() == '':
        return jsonify({'success': False, 'error': '"ran_by" is required'}), 400
    
    mask = territories_gdf['territory_id'] == territory_id
    if mask.sum() == 0:
        return jsonify({'success': False, 'error': 'Territory not found'}), 404
    
    for col in ['last_run_at', 'last_run_by']:
        if col not in territories_gdf.columns:
            territories_gdf[col] = None
    
    territories_gdf.loc[mask, 'last_run_at'] = ran_at_str
    territories_gdf.loc[mask, 'last_run_by'] = ran_by
    territories_gdf.to_file(TERRITORIES_PATH, driver='GeoJSON')
    
    row = territories_gdf.loc[mask].iloc[0]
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
    global territories_gdf
    load_data()
    
    territories_gdf = territories_gdf[territories_gdf['territory_id'] != territory_id]
    
    if len(territories_gdf) > 0:
        territories_gdf.to_file(TERRITORIES_PATH, driver='GeoJSON')
    elif TERRITORIES_PATH.exists():
        TERRITORIES_PATH.unlink()
    
    return jsonify({'success': True})


@app.route('/api/regions', methods=['GET'])
def get_regions():
    global regions_gdf
    load_data()
    if regions_gdf is None or len(regions_gdf) == 0:
        return jsonify({'type': 'FeatureCollection', 'features': []})
    
    features = []
    for idx, row in regions_gdf.iterrows():
        features.append({
            'type': 'Feature',
            'geometry': json.loads(gpd.GeoSeries([row.geometry]).to_json())['features'][0]['geometry'],
            'properties': {'id': row['region_id'], 'name': row['name'], 'color': row.get('color', '#e67e22')}
        })
    
    return jsonify({'type': 'FeatureCollection', 'features': features})


@app.route('/api/regions', methods=['POST'])
def create_region():
    global regions_gdf
    load_data()
    
    data = request.json
    region_id = data['region_id']
    name = data['name']
    color = data.get('color', '#e67e22')
    geometry_data = data['geometry']
    
    polygon = shape(geometry_data)
    new_region = gpd.GeoDataFrame(
        [{'region_id': region_id, 'name': name, 'color': color, 'geometry': polygon}],
        crs='EPSG:4326'
    )
    
    regions_gdf = gpd.GeoDataFrame(
        pd.concat([regions_gdf, new_region], ignore_index=True),
        crs='EPSG:4326'
    ) if len(regions_gdf) > 0 else new_region
    
    regions_gdf.to_file(REGIONS_PATH, driver='GeoJSON')
    
    return jsonify({'success': True, 'region': {'id': region_id, 'name': name, 'color': color}})


@app.route('/api/regions/<region_id>', methods=['DELETE'])
def delete_region(region_id):
    global regions_gdf
    load_data()
    
    regions_gdf = regions_gdf[regions_gdf['region_id'] != region_id]
    
    if len(regions_gdf) > 0:
        regions_gdf.to_file(REGIONS_PATH, driver='GeoJSON')
    elif REGIONS_PATH.exists():
        REGIONS_PATH.unlink()
    
    return jsonify({'success': True})


@app.route('/api/homes/all')
def get_homes_all():
    return jsonify({'type': 'FeatureCollection', 'features': [], 'chunk': 0, 'total': 0, 'hasMore': False})


@app.route('/api/statistics')
def get_statistics():
    global territories_gdf
    load_data()
    
    territory_stats = []
    if territories_gdf is not None and len(territories_gdf) > 0:
        for idx, territory in territories_gdf.iterrows():
            territory_stats.append({
                'id': territory['territory_id'],
                'name': territory['name'],
                'color': _compute_color(territory.get('last_run_at')),
                'last_run_at': _normalize_last_run_at(territory.get('last_run_at')),
                'last_run_by': (None if pd.isna(territory.get('last_run_by')) else territory.get('last_run_by'))
            })
    
    return jsonify({'total_territories': len(territory_stats), 'territories': territory_stats})


# Vercel serverless handler
def handler(request):
    with app.request_context(request.environ):
        return app.full_dispatch_request()
