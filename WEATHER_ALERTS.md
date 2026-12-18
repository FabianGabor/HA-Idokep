# Weather Alerts Implementation

## Overview

The integration exposes Időkép weather alerts as binary sensors. Each sensor reports whether alerts are active, and its attributes carry the alert details. Alerts are read from the hourly forecast page, which is refreshed every 20 minutes.

The entity IDs below are the defaults for new installations (device name `Időkép`). Entities created by earlier versions keep their existing IDs. Look them up under **Settings > Devices & services > Időkép**.

## Binary Sensors

The integration creates the following binary sensors for weather alerts:

### 1. Main Weather Alert Sensor (`binary_sensor.idokep_weather_alert`)

**Purpose**: Indicates if ANY weather alert is currently active

**State**:
- `on` - At least one alert is active
- `off` - No alerts active

**Attributes**:
```yaml
alert_count: 2              # Total number of active alerts
yellow_alerts: 1            # Number of yellow alerts
orange_alerts: 1            # Number of orange alerts
red_alerts: 0               # Number of red alerts
alerts:                     # List of all alerts with details
  - level: "yellow"
    type: "wind"
    description: "Sárga riasztás szélre"
    icon_url: "https://www.idokep.hu/images/..."
  - level: "orange"
    type: "thunderstorm"
    description: "Narancs riasztás zivatar"
    icon_url: "https://www.idokep.hu/images/..."
```

### 2. Yellow Alert Sensor (`binary_sensor.idokep_yellow_weather_alert`)

**Purpose**: Indicates if any YELLOW (sárga) alerts are active

**State**:
- `on` - At least one yellow alert active
- `off` - No yellow alerts

**Attributes**:
```yaml
alert_count: 2              # Number of yellow alerts
alerts:                     # List of yellow alerts
  - type: "wind"
    description: "Sárga riasztás szélre"
    icon_url: "https://www.idokep.hu/images/..."
  - type: "freezing_rain"
    description: "Sárga riasztás ónos esőre"
    icon_url: "https://www.idokep.hu/images/..."
```

### 3. Orange Alert Sensor (`binary_sensor.idokep_orange_weather_alert`)

**Purpose**: Indicates if any ORANGE (narancs) alerts are active

**State**:
- `on` - At least one orange alert active
- `off` - No orange alerts

**Attributes**:
```yaml
alert_count: 1              # Number of orange alerts
alerts:                     # List of orange alerts
  - type: "thunderstorm"
    description: "Narancs riasztás zivatar"
    icon_url: "https://www.idokep.hu/images/..."
```

### 4. Red Alert Sensor (`binary_sensor.idokep_red_weather_alert`)

**Purpose**: Indicates if any RED (piros/vörös) alerts are active

**State**:
- `on` - At least one red alert active
- `off` - No red alerts

**Attributes**:
```yaml
alert_count: 1              # Number of red alerts
alerts:                     # List of red alerts
  - type: "storm"
    description: "Piros riasztás vihar"
    icon_url: "https://www.idokep.hu/images/..."
```

## Alert Types

The integration recognizes and standardizes the following alert types:

| Hungarian Term | English Type | Description |
|---------------|--------------|-------------|
| ónos eső | freezing_rain | Freezing rain warning |
| vihar | storm | Storm warning |
| zivatar | thunderstorm | Thunderstorm warning |
| szél | wind | Wind warning |
| hó | snow | Snow warning |
| eső | rain | Rain warning |
| köd | fog | Fog warning |
| hőség | heat | Heat warning |
| hideg | cold | Cold warning |
| fagy | frost | Frost warning |

## Data Sources

The integration parses alerts from two locations on the Időkép website:

### 1. General Alert Bar (Top of Page)
```html
<div class="container ik alert-bar yellow p-0" id="topalertbar">
    <a href="/radar#riasztas">
        <i class="fas fa-fw fa-exclamation-triangle"></i>
        Sárga riasztás ónos esőre
    </a>
</div>
```

### 2. Hourly Forecast Alerts
```html
<div class="ik genericHourlyAlert">
    <a class="ik d-block w-100 hover-over"
       data-bs-content="Sárga riasztás ónos esőre">
        <img class="ik forecast-alert-icon"
             src="/images/elore3/figyikonok2/onoseso.png">
    </a>
</div>
```

## Automation Examples

### Example 1: Notify on Any Alert
```yaml
automation:
  - alias: "Weather Alert Notification"
    triggers:
      - trigger: state
        entity_id: binary_sensor.idokep_weather_alert
        to: 'on'
    actions:
      - action: notify.mobile_app
        data:
          title: "Weather Alert!"
          message: >
            {{ state_attr('binary_sensor.idokep_weather_alert', 'alert_count') }}
            alert(s) active
```

### Example 2: Critical Red Alert
```yaml
automation:
  - alias: "Critical Weather Alert"
    triggers:
      - trigger: state
        entity_id: binary_sensor.idokep_red_weather_alert
        to: 'on'
    actions:
      - action: notify.mobile_app
        data:
          title: "🚨 CRITICAL WEATHER ALERT"
          message: >
            {% for alert in state_attr('binary_sensor.idokep_red_weather_alert', 'alerts') %}
            {{ alert.description }}
            {% endfor %}
          data:
            priority: high
            sound: alarm.mp3
```

### Example 3: Multiple Alert Types
```yaml
automation:
  - alias: "Wind and Thunder Alert"
    triggers:
      - trigger: state
        entity_id: binary_sensor.idokep_yellow_weather_alert
        to: 'on'
      - trigger: state
        entity_id: binary_sensor.idokep_orange_weather_alert
        to: 'on'
    conditions:
      - condition: template
        value_template: >
          {% set yellow = state_attr('binary_sensor.idokep_yellow_weather_alert', 'alerts') or [] %}
          {% set orange = state_attr('binary_sensor.idokep_orange_weather_alert', 'alerts') or [] %}
          {% set all_alerts = yellow + orange %}
          {{ all_alerts | selectattr('type', 'eq', 'wind') | list | length > 0
             and all_alerts | selectattr('type', 'eq', 'thunderstorm') | list | length > 0 }}
    actions:
      - action: notify.mobile_app
        data:
          message: "Warning: Both wind and thunderstorm alerts active!"
```

### Example 4: Dashboard Card
```yaml
type: entities
title: Weather Alerts
entities:
  - entity: binary_sensor.idokep_weather_alert
    name: Any Active Alerts
  - type: attribute
    entity: binary_sensor.idokep_weather_alert
    attribute: alert_count
    name: Total Alerts
  - entity: binary_sensor.idokep_yellow_weather_alert
    name: Yellow Alerts
  - entity: binary_sensor.idokep_orange_weather_alert
    name: Orange Alerts
  - entity: binary_sensor.idokep_red_weather_alert
    name: Red Alerts
```

Alert texts that match none of these terms get the type `general`.

## Technical Implementation

- `parser.py` parses the alert bar and the hourly alerts in pure functions (no Home Assistant imports). It de-duplicates alerts and groups them by level.
- The coordinator fetches the hourly page every 20 minutes. If that page fails, the previous alerts are kept.
- `binary_sensor.py` describes all alert sensors with `EntityDescription`s. The `alerts` attribute is excluded from the recorder (`_unrecorded_attributes`) to keep the database small.
- Tests: `tests/test_parser.py` (parsing, de-duplication, grouping) and `tests/test_binary_sensor.py` (entity states and attributes).