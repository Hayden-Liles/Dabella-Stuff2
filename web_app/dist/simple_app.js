const { createApp } = Vue;

createApp({
    data() {
        return {
            map: null,
            drawControl: null,
            drawnItems: null,
            territoriesLayer: null,
            stats: {
                total_territories: 0,
                territories: []
            },
            drawingMode: false,
            selectedTerritory: null,
            loading: true,
            loadingText: 'Initializing map...',
            colors: ['#e74c3c', '#3498db', '#2ecc71', '#f39c12', '#9b59b6', '#1abc9c', '#e67e22', '#34495e'],
            runnerNames: [],
            currentRunner: ''
        };
    },
    
    async mounted() {
        await this.initMap();
        this.loadRunnerPrefs();
        await this.loadData();
    },
    
    methods: {
        async initMap() {
            // Initialize map centered on Idaho
            this.map = L.map('map', {
                zoomControl: true,
                attributionControl: true
            }).setView([44.0682, -114.7420], 7); // Idaho center
            
            // Define base layers
            const streetMap = L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
                attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
                subdomains: 'abcd',
                maxZoom: 20
            });
            
            const satellite = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
                attribution: 'Tiles &copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community',
                maxZoom: 20
            });
            
            // Detailed labels overlay (shows more info when zoomed in)
            const labels = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
                maxZoom: 20,
                opacity: 0.6,
                className: 'labels-overlay'
            });
            
            // Create hybrid layer (satellite + labels)
            const hybrid = L.layerGroup([satellite, labels]);
            
            // Add default layer
            streetMap.addTo(this.map);
            
            // Add layer control
            const baseMaps = {
                "Street Map": streetMap,
                "Satellite": satellite,
                "Satellite + Labels": hybrid
            };
            L.control.layers(baseMaps).addTo(this.map);
            
            // Initialize feature groups
            this.drawnItems = new L.FeatureGroup();
            this.map.addLayer(this.drawnItems);
            
            this.territoriesLayer = L.layerGroup().addTo(this.map);
            
            // Initialize drawing control
            this.drawControl = new L.Control.Draw({
                position: 'topright',
                draw: {
                    polygon: {
                        allowIntersection: false,
                        shapeOptions: {
                            color: '#3498db',
                            weight: 3
                        }
                    },
                    rectangle: {
                        shapeOptions: {
                            color: '#3498db',
                            weight: 3
                        }
                    },
                    circle: false,
                    circlemarker: false,
                    marker: false,
                    polyline: false
                },
                edit: {
                    featureGroup: this.drawnItems,
                    remove: false
                }
            });
            
            // Handle drawing events
            this.map.on('draw:created', async (e) => {
                await this.handleDrawComplete(e.layer);
            });
            
            this.loadingText = 'Map initialized';
        },
        
        async loadData() {
            try {
                this.loading = true;
                this.loadingText = 'Loading territories...';
                
                // Load territories
                const territoriesRes = await fetch('/api/territories');
                const territoriesData = await territoriesRes.json();
                this.renderTerritories(territoriesData);
                
                this.loadingText = 'Loading statistics...';
                
                // Load statistics
                await this.refreshStats();
                
                // Fit map to region bounds
                const boundsRes = await fetch('/api/region/bounds');
                const boundsData = await boundsRes.json();
                this.map.fitBounds(boundsData.bounds);
                
                this.loading = false;
            } catch (error) {
                console.error('Error loading data:', error);
                this.loadingText = 'Error loading data';
            }
        },
        
        renderTerritories(geojson) {
            this.territoriesLayer.clearLayers();
            
            if (!geojson.features || geojson.features.length === 0) {
                return;
            }
            
            geojson.features.forEach(feature => {
                const layer = L.geoJSON(feature, {
                    style: {
                        color: feature.properties.color,
                        weight: 3,
                        opacity: 0.8,
                        fillOpacity: 0.1
                    }
                });
                
                layer.bindPopup(`
                    <strong>${feature.properties.name}</strong><br>
                    ID: ${feature.properties.id}
                `);
                
                layer.on('click', () => {
                    this.selectTerritory(feature.properties.id);
                });
                
                this.territoriesLayer.addLayer(layer);
            });
        },
        
        async refreshStats() {
            try {
                const res = await fetch('/api/statistics');
                this.stats = await res.json();
            } catch (error) {
                console.error('Error loading statistics:', error);
            }
        },
        
        formatDateOnly(iso) {
            try {
                if (!iso) return 'N/A';
                const d = new Date(iso);
                if (isNaN(d.getTime())) return iso;
                return d.toLocaleDateString();
            } catch {
                return iso;
            }
        },
        
        loadRunnerPrefs() {
            try {
                const names = JSON.parse(localStorage.getItem('runnerNames') || '[]');
                const current = localStorage.getItem('currentRunner') || '';
                this.runnerNames = Array.isArray(names) ? names : [];
                this.currentRunner = typeof current === 'string' ? current : '';
            } catch {
                this.runnerNames = [];
                this.currentRunner = '';
            }
        },
        
        saveRunnerPrefs() {
            try {
                localStorage.setItem('runnerNames', JSON.stringify(this.runnerNames));
                localStorage.setItem('currentRunner', this.currentRunner || '');
            } catch {}
        },
        
        addRunnerPrompt() {
            const name = prompt('Add runner name');
            if (!name || name.trim() === '') return;
            if (!this.runnerNames.includes(name.trim())) {
                this.runnerNames.push(name.trim());
            }
            this.currentRunner = name.trim();
            this.saveRunnerPrefs();
        },
        
        ensureRunner() {
            if (this.currentRunner && this.currentRunner.trim() !== '') return this.currentRunner.trim();
            const name = prompt('Who ran this territory?', '');
            if (!name || name.trim() === '') return null;
            const trimmed = name.trim();
            if (!this.runnerNames.includes(trimmed)) {
                this.runnerNames.push(trimmed);
            }
            this.currentRunner = trimmed;
            this.saveRunnerPrefs();
            return trimmed;
        },
        
        enableDrawing() {
            this.drawingMode = true;
            this.map.addControl(this.drawControl);
        },
        
        cancelDrawing() {
            this.drawingMode = false;
            this.map.removeControl(this.drawControl);
            this.drawnItems.clearLayers();
        },
        
        async handleDrawComplete(layer) {
            this.loading = true;
            this.loadingText = 'Creating territory...';
            
            try {
                // Get next territory number
                const territoryNum = this.stats.territories.length + 1;
                const territoryId = `T${territoryNum.toString().padStart(3, '0')}`;
                const territoryName = prompt('Enter territory name:', `Territory ${territoryNum}`);
                
                if (!territoryName) {
                    this.loading = false;
                    this.cancelDrawing();
                    return;
                }
                
                // Pick a color
                const color = this.colors[territoryNum % this.colors.length];
                
                // Get geometry
                const geojson = layer.toGeoJSON();
                
                // Send to backend
                const res = await fetch('/api/territories', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        territory_id: territoryId,
                        name: territoryName,
                        color: color,
                        geometry: geojson.geometry
                    })
                });
                
                const result = await res.json();
                if (result.success) {
                    alert(`Territory created successfully!`);
                    // Refresh stats and territories
                    await this.refreshStats();
                    const territoriesRes = await fetch('/api/territories');
                    const territoriesData = await territoriesRes.json();
                    this.renderTerritories(territoriesData);
                }
                this.cancelDrawing();
            } catch (error) {
                console.error('Error creating territory:', error);
                alert('Error creating territory');
            }
            
            this.loading = false;
        },
        
        selectTerritory(territoryId) {
            this.selectedTerritory = this.selectedTerritory === territoryId ? null : territoryId;
            // Highlight on map
            let territoryLayer = null;
            this.territoriesLayer.eachLayer(layer => {
                layer.eachLayer(sublayer => {
                    if (sublayer.feature && sublayer.feature.properties.id === territoryId) {
                        territoryLayer = sublayer;
                        if (this.selectedTerritory === territoryId) {
                            sublayer.setStyle({ weight: 5, opacity: 1 });
                        } else {
                            sublayer.setStyle({ weight: 3, opacity: 0.8 });
                        }
                    }
                });
            });
            // Zoom to territory bounds if selected
            if (this.selectedTerritory === territoryId && territoryLayer) {
                const bounds = territoryLayer.getBounds();
                this.map.fitBounds(bounds, { maxZoom: 16 });
            }
        },
        
        async deleteTerritory(territoryId) {
            if (!confirm('Are you sure you want to delete this territory?')) {
                return;
            }
            
            this.loading = true;
            this.loadingText = 'Deleting territory...';
            
            try {
                const res = await fetch(`/api/territories/${territoryId}`, {
                    method: 'DELETE'
                });
                
                const result = await res.json();
                if (result.success) {
                    // Refresh stats and territories
                    await this.refreshStats();
                    const territoriesRes = await fetch('/api/territories');
                    const territoriesData = await territoriesRes.json();
                    this.renderTerritories(territoriesData);
                }
            } catch (error) {
                console.error('Error deleting territory:', error);
                alert('Error deleting territory');
            }
            
            this.loading = false;
        },
        
        printTerritory(territoryId) {
            const url = `print.html?id=${encodeURIComponent(territoryId)}&homes=0`;
            window.open(url, '_blank');
        },
        
        async markTerritoryRan(territoryId) {
            // Step 1: make sure a runner is selected/entered
            const ranBy = this.ensureRunner();
            if (!ranBy) return;

            // Step 2: explicit confirmation including the runner name
            const confirmed = confirm(`Mark territory ${territoryId} as ran by "${ranBy}"?`);
            if (!confirmed) return;
            
            try {
                this.loading = true;
                this.loadingText = 'Marking as ran...';
                const res = await fetch(`/api/territories/${encodeURIComponent(territoryId)}/run`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ ran_by: ranBy })
                });
                const result = await res.json();
                if (!res.ok || !result.success) {
                    throw new Error(result.error || 'Failed to update');
                }
                // Refresh list and polygon colors
                await this.refreshStats();
                const territoriesRes = await fetch('/api/territories');
                const territoriesData = await territoriesRes.json();
                this.renderTerritories(territoriesData);
            } catch (err) {
                console.error('Error marking as ran:', err);
                alert('Error marking territory as ran.');
            } finally {
                this.loading = false;
            }
        },
        
        async refreshData() {
            this.loading = true;
            this.loadingText = 'Refreshing...';
            
            // Clear layers
            this.territoriesLayer.clearLayers();
            this.drawnItems.clearLayers();
            
            // Reload
            await this.loadData();
        }
    }
}).mount('#app');
