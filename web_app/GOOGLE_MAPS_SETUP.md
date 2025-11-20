# Google Maps Integration Setup

Your territory editor now has Google Maps integration with beautiful satellite imagery, street names, and house numbers!

## 🔑 Getting Your Google Maps API Key

1. **Go to Google Cloud Console**
   - Visit: https://console.cloud.google.com/

2. **Create a New Project** (if you don't have one)
   - Click "Select a Project" → "New Project"
   - Name it something like "Territory Editor"
   - Click "Create"

3. **Enable the Maps JavaScript API**
   - Go to: https://console.cloud.google.com/apis/library
   - Search for "Maps JavaScript API"
   - Click on it and click "Enable"

4. **Create an API Key**
   - Go to: https://console.cloud.google.com/apis/credentials
   - Click "Create Credentials" → "API Key"
   - Copy your new API key

5. **Restrict Your API Key** (Recommended for security)
   - Click on your API key to edit it
   - Under "Application restrictions":
     - Select "HTTP referrers"
     - Add: `http://localhost:5001/*`
   - Under "API restrictions":
     - Select "Restrict key"
     - Choose "Maps JavaScript API"
   - Click "Save"

## 📝 Adding Your API Key to the App

1. Open `web_app/dist/googlemaps.html`
2. Find line 271: `const GOOGLE_MAPS_API_KEY = 'YOUR_API_KEY_HERE';`
3. Replace `YOUR_API_KEY_HERE` with your actual API key
4. Save the file

## 🚀 Running the App

```powershell
cd web_app
python simple_server.py
```

Then open your browser to:
- **Google Maps version**: http://localhost:5001/google
- **Original version**: http://localhost:5001/

## ✨ Features

### Map Types
- **Roadmap**: Clean street view with street names and numbers
- **Satellite**: High-resolution satellite imagery
- **Hybrid**: Satellite imagery WITH street names and labels (BEST OPTION!)
- **Terrain**: Topographical view

### View Controls
- Use the radio buttons in the top-left to switch between map types
- Click "Toggle Satellite View" button to quickly switch between roadmap and hybrid
- Zoom in close to see house numbers and detailed street labels

### Drawing Territories
1. Click "✏️ Draw New Territory"
2. Click points on the map to create your boundary
3. Double-click or use the "Save Territory" button when done
4. Enter a name and save

### Managing Territories
- Click territories in the sidebar to highlight and zoom to them
- Delete territories with the red × button
- All changes sync with your existing data.geojson file

## 💡 Tips for Best View

1. **For satellite with street names**: Use "Hybrid" view
2. **For house numbers**: Zoom in to zoom level 18-20
3. **For clean satellite**: Use "Satellite" view (no labels)
4. **For navigation**: Use "Roadmap" view

## 💰 Pricing

Google Maps offers:
- **$200 free credit per month**
- This equals about **28,000 map loads per month** for free
- Perfect for personal/small business use

## 🔧 Troubleshooting

**API Key Error?**
- Make sure you enabled "Maps JavaScript API" in Google Cloud Console
- Check that your API key is correctly pasted in the HTML file
- Verify billing is enabled on your Google Cloud project

**Map not loading?**
- Check browser console (F12) for error messages
- Ensure the server is running on port 5001
- Try clearing browser cache

**Can't see house numbers?**
- Zoom in closer (level 18-20)
- Use "Hybrid" or "Roadmap" view
- Some rural areas may not have house numbers in Google's database

## 📊 Comparison: Google Maps vs Original

| Feature | Google Maps | Original (Leaflet) |
|---------|-------------|-------------------|
| Satellite Quality | ⭐⭐⭐⭐⭐ Excellent | ⭐⭐⭐ Good |
| Street Names | ⭐⭐⭐⭐⭐ Crystal clear | ⭐⭐⭐ Good |
| House Numbers | ⭐⭐⭐⭐⭐ Yes | ❌ No |
| Update Frequency | ⭐⭐⭐⭐⭐ Very frequent | ⭐⭐⭐ Moderate |
| 3D Buildings | ⭐⭐⭐⭐⭐ Yes (tilt view) | ❌ No |
| Street View | ⭐⭐⭐⭐⭐ Integrated | ❌ No |
| Cost | $0-$200/mo | Free |

## 🎯 Recommended Settings

For territory management work, we recommend:
- **View**: Hybrid (satellite + labels)
- **Zoom**: 15-17 for neighborhoods, 18-20 for individual houses
- **Features**: Enable Street View to verify locations

Enjoy your enhanced mapping experience!
