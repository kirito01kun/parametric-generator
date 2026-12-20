# Vase Maker: presets

Made by `python cli/main.py gallery vase` (generator v0.5.0). Do not edit by hand.

### Classic

![classic](classic.png)

`classic`: all defaults

### Ribbed cylinder

![ribbed-cylinder](ribbed-cylinder.png)

`ribbed-cylinder`: profile=cylinder, height_mm=85, base_radius_mm=30, ribs=12, rib_depth_mm=2.5

### Twisted tulip

![twisted-tulip](twisted-tulip.png)

`twisted-tulip`: height_mm=90, base_radius_mm=28, neck_radius_mm=26, bulge_mm=14, ribs=8, rib_depth_mm=4, twist_deg=120

### Amphora

![amphora](amphora.png)

`amphora`: profile=amphora, height_mm=90, base_radius_mm=28, neck_radius_mm=18, bulge_mm=10

### Slim bottle

![slim-bottle](slim-bottle.png)

`slim-bottle`: profile=bottle, height_mm=90, base_radius_mm=24, neck_radius_mm=11

### Bud vase

![bud-vase](bud-vase.png)

`bud-vase`: profile=bottle, height_mm=70, base_radius_mm=26, neck_radius_mm=12, wall_mm=1.2

### Hourglass twist

![hourglass-twist](hourglass-twist.png)

`hourglass-twist`: profile=hourglass, height_mm=90, base_radius_mm=38, neck_radius_mm=34, bulge_mm=16, ribs=10, rib_depth_mm=3, twist_deg=-90

### Tapered ribbed

![tapered-ribbed](tapered-ribbed.png)

`tapered-ribbed`: profile=tapered, height_mm=85, base_radius_mm=24, neck_radius_mm=42, ribs=16, rib_depth_mm=2, twist_deg=60

### Fluted column

![fluted-column](fluted-column.png)

`fluted-column`: profile=cylinder, height_mm=90, base_radius_mm=28, ribs=20, rib_depth_mm=3

### Hex tower

![hex-tower](hex-tower.png)

`hex-tower`: profile=cylinder, height_mm=90, base_radius_mm=30, cross_section=6 sides, corner_radius_mm=3, twist_deg=60

### Triangle twist

![triangle-twist](triangle-twist.png)

`triangle-twist`: profile=tapered, height_mm=90, base_radius_mm=32, neck_radius_mm=24, cross_section=3 sides, corner_radius_mm=6, twist_deg=120

### Octagon vase

![octagon-vase](octagon-vase.png)

`octagon-vase`: height_mm=85, base_radius_mm=30, neck_radius_mm=24, bulge_mm=6, cross_section=8 sides, corner_radius_mm=4

### Square flutes

![square-flutes](square-flutes.png)

`square-flutes`: profile=cylinder, height_mm=80, base_radius_mm=32, cross_section=4 sides, corner_radius_mm=8, flutes=8, flute_depth_mm=1.5, twist_deg=45

### Fluted urn

![fluted-urn](fluted-urn.png)

`fluted-urn`: profile=amphora, height_mm=90, base_radius_mm=28, neck_radius_mm=20, bulge_mm=8, flutes=12, flute_depth_mm=2

### Ripple column

![ripple-column](ripple-column.png)

`ripple-column`: profile=cylinder, height_mm=90, base_radius_mm=28, wave_amplitude_mm=1.2, wave_count=5

### Ripple bottle

![ripple-bottle](ripple-bottle.png)

`ripple-bottle`: profile=bottle, height_mm=90, base_radius_mm=28, neck_radius_mm=13, wave_amplitude_mm=0.8, wave_count=6

### Ripple twist

![ripple-twist](ripple-twist.png)

`ripple-twist`: height_mm=90, base_radius_mm=28, neck_radius_mm=22, bulge_mm=8, wave_amplitude_mm=1, wave_count=4, ribs=10, rib_depth_mm=2, twist_deg=90

### Swan neck

![swan-neck](swan-neck.png)

`swan-neck`: profile=custom, height_mm=150, profile_points=[[0, 24], [0.12, 30], [0.35, 19], [0.7, 12], [0.9, 14], [1, 21]]

### Ogee urn

![ogee-urn](ogee-urn.png)

`ogee-urn`: profile=custom, height_mm=120, profile_points=[[0, 18], [0.1, 24], [0.3, 38], [0.6, 29], [0.85, 22], [1, 30]], ribs=12, rib_depth_mm=2

### Banded urn

![banded-urn](banded-urn.png)

`banded-urn`: profile=custom, height_mm=130, style_mode=parts, part_blend_mm=12, profile_points=[[0, 26], [0.2, 33], [0.55, 36], [0.8, 27], [1, 30]], parts=[{"cross_section": "round", "ribs": 0}, {"cross_section": "round", "ribs": 12, "rib_depth_mm": 3, "twist_deg": 90}, {"cross_section": "6 sides", "corner_radius_mm": 4, "twist_deg": -30}, {"cross_section": "round", "flutes": 16, "flute_depth_mm": 2.5}]
