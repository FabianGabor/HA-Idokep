---
applyTo: "README.md,WEATHER_ALERTS.md,CONTRIBUTING.md"
---

# User and contributor documentation

- Write in Hungarian, informal tone (tegezés), with HA UI wording (e.g. **Beállítások > Eszközök és szolgáltatások**).
- Keep facts in sync with code: refresh intervals (`const.py`), cache limits (`coordinator.py`), entity IDs and attributes, minimum HA version (`hacs.json`).
- Entity ID examples are defaults for new installs (e.g. `weather.idokep_budapest`, `binary_sensor.idokep_budapest_vihar_varhato_az_elkovetkezo_oraban`): `<domain>.idokep_<location>_<entity>` with the slug of the Hungarian name in `hu.json`. Call entities by their Hungarian name.
- YAML examples use current syntax (`triggers:`/`trigger:`, `actions:`/`action:`).
- Record user-visible behaviour changes in `README.md` under **Frissítés korábbi verzióról**.
