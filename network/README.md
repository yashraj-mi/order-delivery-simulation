# Network file

Put any SUMO network here as `map.net.xml`, or keep its own name and change
`NETWORK_FILE` in `config/settings.py`.

It must be built from OpenStreetMap (or otherwise have a geo-projection),
so that latitude and longitude can be converted.

## Build one from OpenStreetMap

1. Open https://www.openstreetmap.org, click **Export** and save the area as `map.osm`.
2. Run:

```bash
netconvert --osm-files map.osm -o network/map.net.xml \
  --geometry.remove --roundabouts.guess --junctions.join \
  --tls.guess-signals --tls.discard-simple --tls.join
```

On Windows Command Prompt, write it on one line without the `\`.
