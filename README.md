# Priority State

<!-- ha-marketplace:exclude-start -->

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jeremy-patterson&repository=hacs-state-manager&category=integration)

<!-- ha-marketplace:exclude-end -->

A Home Assistant custom integration that controls a light's color based on priority rules. When a watched entity turns on, its assigned rule fires and sets the target light to that rule's color. If multiple entities are on simultaneously, the lowest priority number wins. If no entities are active, the light turns off.

## Features

- **Priority-based rules** — assign each entity a priority; lower number = higher priority
- **RGB color control** — pick any color per rule; the light changes instantly when a rule activates
- **Rich entity selectors** — configure rules with HA's standard entity picker and color selector
- **Config flow UI** — all rule management happens through the integration's Configure dialog
- **Lovelace card** — visual dashboard showing all rules, their states, and the active winner
- **Debug mode** — toggle verbose logging and per-rule entity toggle buttons on the card
- **Live notifications** — mirror the active rule to Home Assistant Companion Live Activities on one or more mobile devices
- **Services** — add, update, and remove rules programmatically via Developer Tools

<!-- ha-marketplace:exclude-start -->

## Installation

### Marketplace (recommended for Home Assistant 2026.11 and later)

1. Click the Marketplace badge above or open **Settings → Marketplace**.
2. Select **Add from link** and enter `https://github.com/jeremy-patterson/hacs-state-manager`. Choose **Integration** if prompted.
3. Open **Priority State** and select **Install**.
4. Continue to setup. For updates, restart Home Assistant when prompted.

If you previously installed Priority State through HACS, Home Assistant automatically migrates it to the Marketplace when you upgrade to 2026.11 or later.

### HACS (Home Assistant 2026.4 through 2026.10)

1. [Open Priority State in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=jeremy-patterson&repository=hacs-state-manager&category=integration) or go to **HACS → three dots → Custom repositories**
2. Add `https://github.com/jeremy-patterson/hacs-state-manager` with category **Integration**
3. Click **Install** on Priority State
4. Restart Home Assistant

### Manual

Copy the `custom_components/priority_state/` directory into your Home Assistant's `custom_components/` directory and restart.

<!-- ha-marketplace:exclude-end -->

## Usage

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **Priority State** and select your target light
3. Click **Configure** to add rules:
   - **Name** — a friendly label for the rule
   - **Entity** — the binary sensor, switch, or other on/off entity to watch
   - **Priority** — lower number = higher priority (wins when multiple rules are active)
   - **Color** — the RGB color the light should show when this rule wins
   - **Enabled** — toggle a rule on/off without deleting it
4. Add the **Priority State** card to a Lovelace dashboard for a live view
5. In **Configure → Configure live notifications**, choose one or more Home Assistant Companion mobile devices. The activity is updated whenever the active rule changes.

### Lovelace Card

The card is bundled and registered with Lovelace when the integration is set up. No manual resource setup needed — it just appears in the card picker.

1. Edit a dashboard, click **Add Card**
2. Search for **Priority State**
3. The card auto-detects the integration's sensor entity when one instance is configured. If you configure multiple instances, set `entry_id` in the card YAML to select the desired instance.

```yaml
type: custom:priority-state-card
entry_id: 01JEXAMPLEENTRYID
```

The card shows:

- Target light status (on/off + current color dot)
- All rules sorted by priority with color swatches
- ON/OFF indicators per entity
- Active winner highlighted in blue
- Edit/delete/add buttons for rule management
- Debug toggle buttons when debug mode is enabled

### Services

- `priority_state.add_rule` — add a new rule
- `priority_state.update_rule` — update an existing rule
- `priority_state.remove_rule` — remove a rule by ID
- `priority_state.clear_rules` — remove all rules

When multiple Priority State instances are configured, include the target config entry's `entry_id` in service data. The ID is available as an attribute on the Priority State sensor.

## Development

This integration was built with the [integration blueprint](https://github.com/jpawlowski/hacs.integration_blueprint) template.

### Scripts

```bash
script/develop      # Start local HA instance
script/logs         # Show and follow the local HA log
script/check        # Full validation suite
script/lint         # Auto-fix formatting
script/type-check   # Pyright type checking
```

## License

MIT
