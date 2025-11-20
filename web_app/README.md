# Territory Editor - Professional Web Edition

A modern, high-performance web application for territory management using Vue 3 + Leaflet.js + Flask.

## Features

✨ **Beautiful, Professional Interface**
- Clean, modern design with dark sidebar
- Real-time statistics and progress tracking
- Smooth animations and transitions

🗺️ **High-Performance Mapping**
- Leaflet.js with CartoDB Positron basemap (crisp at all zoom levels)
- Efficient marker clustering for 167k+ homes
- Hardware-accelerated rendering
- Smooth pan and zoom

🎯 **Territory Management**
- Draw polygons or rectangles to create territories
- Visual territory selection and highlighting
- One-click territory deletion
- Automatic home assignment via spatial joins

📊 **Real-Time Statistics**
- Total homes, assigned/unassigned counts
- Completion percentage with progress bar
- Per-territory home counts
- Instant updates after every change

## Installation

1. Install Python dependencies:
```powershell
cd web_app
pip install -r requirements.txt
```

## Usage

1. Start the Flask server:
```powershell
cd web_app
python server.py
```

2. Open your browser to:
```
http://localhost:5000
```

3. The application will automatically:
   - Load all 167,921 homes from parcelspublic.shp
   - Load existing territories from ../data.geojson
   - Display statistics and render the map

## How to Use

### Drawing a New Territory
1. Click "✏️ Draw New Territory" button
2. Use the drawing tools (polygon or rectangle) in the top-right of the map
3. Draw your territory boundary
4. Enter a name when prompted
5. Homes are automatically assigned!

### Managing Territories
- Click a territory in the sidebar to highlight it on the map
- Click the red × button to delete a territory
- All changes are automatically saved to data.geojson

### Viewing Statistics
- Sidebar shows real-time statistics
- Progress bar displays completion percentage
- Each territory shows its home count

## Technical Details

### Backend (Flask)
- `server.py` - Flask API server
- Endpoints:
  - `GET /api/homes/bounds` - Get map bounds
  - `GET /api/homes/all` - Get all homes (chunked)
  - `GET /api/territories` - Get all territories
  - `POST /api/territories` - Create new territory
  - `POST /api/territories/<id>/run` - Mark territory as run (who/when)
  - `DELETE /api/territories/<id>` - Delete territory
  - `GET /api/statistics` - Get statistics

#### Territory Run Metadata & Coloring
- Each territory now stores:
  - `last_run_at` (ISO 8601 string, UTC)
  - `last_run_by` (string)
- The API computes the `color` for territories dynamically based on `last_run_at`:
  - Red `#FF0000`: ran within the last 2 months
  - Gray `#0373fc`: otherwise (or missing date)
- Mark a territory as run:

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:5000/api/territories/<TERRITORY_ID>/run" -ContentType 'application/json' -Body (@{ ran_by = 'Alice' } | ConvertTo-Json)
```

Optionally set a custom timestamp:

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:5000/api/territories/<TERRITORY_ID>/run" -ContentType 'application/json' -Body (@{ ran_by = 'Alice'; ran_at = '2025-11-15T12:00:00Z' } | ConvertTo-Json)
```

### Frontend (Vue 3 + Leaflet)
- `dist/index.html` - Main HTML structure
- `dist/app.js` - Vue 3 application logic
- Uses Leaflet.js for mapping
- Uses Leaflet.draw for drawing tools
- Uses Leaflet.markercluster for efficient marker rendering

### Data Flow
1. Flask loads parcel shapefile and territories GeoJSON
2. Frontend requests data via REST API
3. Homes loaded in chunks (20k at a time) for performance
4. Drawing creates new territory → Flask assigns homes via spatial join → Saves to GeoJSON
5. Statistics automatically update

## Performance

- **Initial Load**: ~5-10 seconds for 167k homes (chunked loading)
- **Marker Clustering**: Efficient rendering at all zoom levels
- **Smooth Interactions**: Hardware-accelerated pan/zoom
- **Crisp Basemap**: Vector tiles look perfect at any zoom level

## Advantages Over Desktop App

✅ **Better Mapping** - Leaflet.js is purpose-built for web mapping
✅ **Professional Basemaps** - No alignment or quality issues
✅ **Smooth Performance** - Hardware-accelerated rendering
✅ **Modern UI** - Clean, responsive interface
✅ **Easy to Share** - Just send the URL to teammates
✅ **Cross-Platform** - Works on any device with a browser

## File Structure

```
web_app/
├── server.py           # Flask backend
├── requirements.txt    # Python dependencies
├── README.md          # This file
└── dist/              # Frontend files
    ├── index.html     # Main HTML
    └── app.js         # Vue application
```

## Troubleshooting

**Port already in use?**
```powershell
# Change port in server.py, line 198:
app.run(debug=True, port=5001, host='0.0.0.0')
```

**Data not loading?**
- Ensure parcelspublic.shp exists in ../ParcelPoly/
- Check console for error messages
- Verify file paths in server.py

**Slow performance?**
- Disable clustering by removing markerClusterGroup
- Reduce chunk size in server.py
- Use sampling for initial load
