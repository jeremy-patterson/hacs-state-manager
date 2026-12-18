from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import timedelta
from unittest.mock import ANY, patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed, async_mock_service

from custom_components.priority_state.rule_manager import RuleManager
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util


async def test_add_rule(manager: RuleManager) -> None:
    rule = await manager.async_add_rule(
        name="Test Rule",
        entity_id="binary_sensor.test",
        priority=5,
        hue=120.0,
        saturation=80.0,
        enabled=True,
    )

    assert rule["name"] == "Test Rule"
    assert rule["entity_id"] == "binary_sensor.test"
    assert rule["priority"] == 5
    assert rule["hs_color"] == [120.0, 80.0]
    assert rule.get("enabled", True) is True
    assert "id" in rule
    assert len(manager.rules) == 1


async def test_add_rule_coerces_priority(manager: RuleManager) -> None:
    rule = await manager.async_add_rule(
        name="Coerce",
        entity_id="binary_sensor.test",
        priority=5.7,
        hue=0.0,
        saturation=0.0,
    )
    assert rule["priority"] == 5


async def test_add_rule_defaults_enabled(manager: RuleManager) -> None:
    rule = await manager.async_add_rule(
        name="Defaults",
        entity_id="binary_sensor.test",
        priority=1,
        hue=0.0,
        saturation=0.0,
    )
    assert rule.get("enabled", True) is True


async def test_add_rule_disabled(manager: RuleManager) -> None:
    rule = await manager.async_add_rule(
        name="Disabled",
        entity_id="binary_sensor.test",
        priority=1,
        hue=0.0,
        saturation=0.0,
        enabled=False,
    )
    assert rule.get("enabled") is False


async def test_remove_rule(manager: RuleManager) -> None:
    rule = await manager.async_add_rule(
        name="To Remove",
        entity_id="binary_sensor.test",
        priority=1,
        hue=0.0,
        saturation=0.0,
    )
    assert len(manager.rules) == 1

    await manager.async_remove_rule(rule["id"])
    assert len(manager.rules) == 0


async def test_remove_nonexistent_rule(manager: RuleManager) -> None:
    await manager.async_remove_rule("nonexistent_id")
    assert len(manager.rules) == 0


async def test_update_rule(manager: RuleManager) -> None:
    rule = await manager.async_add_rule(
        name="Original",
        entity_id="binary_sensor.test",
        priority=1,
        hue=0.0,
        saturation=0.0,
    )

    await manager.async_update_rule(
        rule["id"],
        name="Updated",
        entity_id="binary_sensor.test",
        priority=10,
        hue=200.0,
        saturation=50.0,
        enabled=False,
    )

    updated = manager.rules[0]
    assert updated["name"] == "Updated"
    assert updated["priority"] == 10
    assert updated["hs_color"] == [200.0, 50.0]
    assert updated.get("enabled") is False


async def test_update_rule_partial(manager: RuleManager) -> None:
    rule = await manager.async_add_rule(
        name="Partial",
        entity_id="binary_sensor.test",
        priority=1,
        hue=0.0,
        saturation=0.0,
    )

    await manager.async_update_rule(
        rule["id"],
        name="Partially Updated",
    )

    updated = manager.rules[0]
    assert updated["name"] == "Partially Updated"
    assert updated["priority"] == 1
    assert updated["hs_color"] == [0.0, 0.0]


async def test_clear_rules(manager: RuleManager) -> None:
    await manager.async_add_rule(
        name="Rule 1",
        entity_id="binary_sensor.one",
        priority=1,
        hue=0.0,
        saturation=0.0,
    )
    await manager.async_add_rule(
        name="Rule 2",
        entity_id="binary_sensor.two",
        priority=2,
        hue=0.0,
        saturation=0.0,
    )
    assert len(manager.rules) == 2

    await manager.async_clear_rules()
    assert len(manager.rules) == 0


async def test_is_entity_id_used(manager: RuleManager) -> None:
    await manager.async_add_rule(
        name="Exists",
        entity_id="binary_sensor.test",
        priority=1,
        hue=0.0,
        saturation=0.0,
    )

    assert manager.is_entity_id_used("binary_sensor.test") is True
    assert manager.is_entity_id_used("binary_sensor.other") is False


async def test_is_entity_id_used_excludes_rule_id(manager: RuleManager) -> None:
    rule = await manager.async_add_rule(
        name="Exclude Me",
        entity_id="binary_sensor.test",
        priority=1,
        hue=0.0,
        saturation=0.0,
    )

    assert manager.is_entity_id_used("binary_sensor.test", exclude_rule_id=rule["id"]) is False


async def test_evaluate_lowest_priority_wins(hass: HomeAssistant, manager: RuleManager) -> None:
    await manager.async_add_rule(
        name="High Priority",
        entity_id="binary_sensor.high",
        priority=1,
        hue=0.0,
        saturation=100.0,
    )
    await manager.async_add_rule(
        name="Low Priority",
        entity_id="binary_sensor.low",
        priority=10,
        hue=240.0,
        saturation=100.0,
    )

    hass.states.async_set("binary_sensor.high", "on")
    hass.states.async_set("binary_sensor.low", "on")

    with (
        patch.object(manager, "_notify_update"),
        patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call,
    ):
        await manager._evaluate()

    mock_service_call.assert_any_call(
        "light",
        "turn_on",
        {
            "entity_id": "light.test",
            "hs_color": [0.0, 100.0],
        },
        blocking=True,
        context=ANY,
    )


async def test_disabled_rules_skipped(hass: HomeAssistant, manager: RuleManager) -> None:
    await manager.async_add_rule(
        name="Disabled",
        entity_id="binary_sensor.disabled",
        priority=1,
        hue=0.0,
        saturation=100.0,
        enabled=False,
    )
    await manager.async_add_rule(
        name="Enabled",
        entity_id="binary_sensor.enabled",
        priority=10,
        hue=240.0,
        saturation=100.0,
    )

    hass.states.async_set("binary_sensor.disabled", "on")
    hass.states.async_set("binary_sensor.enabled", "on")

    with (
        patch.object(manager, "_notify_update"),
        patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call,
    ):
        await manager._evaluate()

    mock_service_call.assert_any_call(
        "light",
        "turn_on",
        {
            "entity_id": "light.test",
            "hs_color": [240.0, 100.0],
        },
        blocking=True,
        context=ANY,
    )


async def test_no_active_rules_turns_light_off(hass: HomeAssistant, manager: RuleManager) -> None:
    await manager.async_add_rule(
        name="Inactive",
        entity_id="binary_sensor.test",
        priority=1,
        hue=0.0,
        saturation=0.0,
    )

    hass.states.async_set("binary_sensor.test", "off")

    with (
        patch.object(manager, "_notify_update"),
        patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call,
    ):
        await manager._evaluate()

    mock_service_call.assert_any_call(
        "light",
        "turn_off",
        {"entity_id": "light.test"},
        blocking=True,
        context=ANY,
    )


async def test_active_rule_turns_light_on(hass: HomeAssistant, manager: RuleManager) -> None:
    await manager.async_add_rule(
        name="Active",
        entity_id="binary_sensor.test",
        priority=1,
        hue=120.0,
        saturation=80.0,
    )

    hass.states.async_set("binary_sensor.test", "on")

    with (
        patch.object(manager, "_notify_update"),
        patch("homeassistant.core.ServiceRegistry.async_call") as mock_service_call,
    ):
        await manager._evaluate()

    mock_service_call.assert_any_call(
        "light",
        "turn_on",
        {
            "entity_id": "light.test",
            "hs_color": [120.0, 80.0],
        },
        blocking=True,
        context=ANY,
    )


async def test_save_persists_rules(manager: RuleManager) -> None:
    with patch.object(manager, "async_save") as mock_save:
        await manager.async_add_rule(
            name="Persist",
            entity_id="binary_sensor.test",
            priority=1,
            hue=0.0,
            saturation=0.0,
        )
        mock_save.assert_called_once()

    with patch.object(manager, "async_save") as mock_save:
        rule = manager.rules[0]
        await manager.async_remove_rule(rule["id"])
        mock_save.assert_called_once()


async def test_rules_property_returns_copy(manager: RuleManager) -> None:
    await manager.async_add_rule(
        name="Copy Test",
        entity_id="binary_sensor.test",
        priority=1,
        hue=0.0,
        saturation=0.0,
    )

    rules_copy = manager.rules
    rules_copy.clear()

    assert len(manager.rules) == 1


async def test_update_tracking(manager: RuleManager) -> None:
    await manager.async_add_rule(
        name="Tracked",
        entity_id="binary_sensor.test",
        priority=1,
        hue=0.0,
        saturation=0.0,
    )

    await manager.async_remove_rule(manager.rules[0]["id"])

    assert len(manager.rules) == 0


async def test_register_update_callback(manager: RuleManager) -> None:
    callback_called = False

    def callback() -> None:
        nonlocal callback_called
        callback_called = True

    manager.register_update_callback(callback)

    with patch.object(manager, "_evaluate"):
        await manager.async_add_rule(
            name="Callback Test",
            entity_id="binary_sensor.test",
            priority=1,
            hue=0.0,
            saturation=0.0,
        )

    assert callback_called is True


async def test_multiple_callbacks(manager: RuleManager) -> None:
    calls: list[str] = []

    def cb1() -> None:
        calls.append("cb1")

    def cb2() -> None:
        calls.append("cb2")

    manager.register_update_callback(cb1)
    manager.register_update_callback(cb2)

    with patch.object(manager, "_evaluate"):
        await manager.async_add_rule(
            name="Multi",
            entity_id="binary_sensor.test",
            priority=1,
            hue=0.0,
            saturation=0.0,
        )

    assert calls == ["cb1", "cb2"]


@pytest.fixture
async def stateful_light(hass: HomeAssistant, manager: RuleManager) -> AsyncIterator[list[ServiceCall]]:
    """Report light state changes using the tuple format supplied by HA lights."""
    calls: list[ServiceCall] = []

    async def turn_on(call: ServiceCall) -> None:
        calls.append(call)
        hue, saturation = call.data["hs_color"]
        hass.states.async_set("light.test", "on", {"hs_color": (round(hue, 1), round(saturation, 1))})

    async def turn_off(call: ServiceCall) -> None:
        calls.append(call)
        hass.states.async_set("light.test", "off")

    hass.services.async_register("light", "turn_on", turn_on)
    hass.services.async_register("light", "turn_off", turn_off)
    hass.states.async_set("light.test", "off")
    await hass.async_block_till_done()
    yield calls
    await manager.async_stop()
    await hass.async_block_till_done()


async def test_state_changes_control_light_without_notifications(
    hass: HomeAssistant, manager: RuleManager, stateful_light: list[ServiceCall]
) -> None:
    hass.states.async_set("binary_sensor.low", "off")
    hass.states.async_set("binary_sensor.high", "unavailable")
    await manager.async_add_rule("Low", "binary_sensor.low", 10, 120.012, 80.012)
    await manager.async_add_rule("High", "binary_sensor.high", 1, 240.0, 100.0)
    await manager.async_start()
    await hass.async_block_till_done()
    assert not manager.notification_devices
    assert not manager.notification_services
    notifications = async_mock_service(hass, "notify", "mobile_app_phone")
    stateful_light.clear()

    hass.states.async_set("binary_sensor.low", "on")
    await hass.async_block_till_done()
    assert hass.states.get("light.test").state == "on"
    assert hass.states.get("light.test").attributes["hs_color"] == (120.0, 80.0)
    assert len(stateful_light) == 1

    hass.states.async_set("binary_sensor.high", "on")
    await hass.async_block_till_done()
    assert hass.states.get("light.test").attributes["hs_color"] == (240.0, 100.0)

    hass.states.async_set("binary_sensor.high", "off")
    await hass.async_block_till_done()
    assert hass.states.get("light.test").attributes["hs_color"] == (120.0, 80.0)

    hass.states.async_set("binary_sensor.low", "off")
    await hass.async_block_till_done()
    assert hass.states.get("light.test").state == "off"
    assert len(stateful_light) == 4
    assert not notifications


async def test_notifications_follow_winner_changes_only(
    hass: HomeAssistant, manager: RuleManager, stateful_light: list[ServiceCall]
) -> None:
    entry = MockConfigEntry(domain="mobile_app")
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("mobile_app", "phone-id")}, name="Phone"
    )
    second_entry = MockConfigEntry(domain="mobile_app")
    second_entry.add_to_hass(hass)
    second_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=second_entry.entry_id, identifiers={("mobile_app", "tablet-id")}, name="Tablet"
    )
    manager.notification_devices = [device.id, second_device.id]
    # The same device must only receive one notification even if configured via both paths.
    manager.notification_services = ["notify.mobile_app_phone"]
    notifications = async_mock_service(hass, "notify", "mobile_app_phone")
    second_notifications = async_mock_service(hass, "notify", "mobile_app_tablet")
    hass.states.async_set("binary_sensor.high", "off")
    hass.states.async_set("binary_sensor.low", "off")
    await manager.async_add_rule("High", "binary_sensor.high", 1, 0.0, 100.0)
    await manager.async_add_rule("Low", "binary_sensor.low", 10, 120.0, 100.0)
    await manager.async_start()
    await hass.async_block_till_done()
    notifications.clear()
    second_notifications.clear()
    stateful_light.clear()

    hass.states.async_set("binary_sensor.high", "on")
    await hass.async_block_till_done()
    assert len(notifications) == 1
    assert notifications[0].data["message"].startswith("High · active since")
    assert [call.data for call in second_notifications] == [call.data for call in notifications]

    for value in range(10):
        hass.states.async_set("binary_sensor.high", "on", {"attribute": value})
        hass.states.async_set("binary_sensor.low", "on" if value % 2 == 0 else "off")
        await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.low", "on")
    await hass.async_block_till_done()
    assert len(notifications) == 1
    assert len(second_notifications) == 1
    assert len(stateful_light) == 1

    # External changes to the light are corrected without sending another notification.
    hass.states.async_set("light.test", "off")
    await hass.async_block_till_done()
    assert hass.states.get("light.test").state == "on"
    assert len(notifications) == 1
    assert len(second_notifications) == 1

    hass.states.async_set("binary_sensor.high", "off")
    await hass.async_block_till_done()
    assert len(notifications) == 2
    assert notifications[-1].data["message"].startswith("Low · active since")

    hass.states.async_set("binary_sensor.low", "off")
    await hass.async_block_till_done()
    assert len(notifications) == 3
    assert notifications[-1].data["message"] == "clear_notification"
    assert len({call.data["data"]["tag"] for call in notifications}) == 1
    assert [call.data for call in second_notifications] == [call.data for call in notifications]


async def test_light_feedback_from_own_command_does_not_repeat_command(
    hass: HomeAssistant, manager: RuleManager, stateful_light: list[ServiceCall]
) -> None:
    async def turn_on(call: ServiceCall) -> None:
        stateful_light.append(call)
        # This light cannot precisely reproduce the requested color.
        hass.states.async_set("light.test", "on", {"hs_color": (125.0, 75.0)}, context=call.context)

    hass.services.async_register("light", "turn_on", turn_on)
    hass.states.async_set("binary_sensor.test", "off")
    await manager.async_add_rule("Active", "binary_sensor.test", 1, 120.0, 80.0)
    await manager.async_start()
    await hass.async_block_till_done()
    stateful_light.clear()

    hass.states.async_set("binary_sensor.test", "on")
    await hass.async_block_till_done()
    assert hass.states.get("light.test").state == "on"
    assert len(stateful_light) == 1

    # A subsequent external command is still corrected once.
    hass.states.async_set("light.test", "off")
    await hass.async_block_till_done()
    assert hass.states.get("light.test").state == "on"
    assert len(stateful_light) == 2


async def test_notification_service_registered_after_start(
    hass: HomeAssistant, manager: RuleManager, stateful_light: list[ServiceCall]
) -> None:
    manager.notification_services = ["mobile_app_phone"]
    hass.states.async_set("binary_sensor.test", "on")
    await manager.async_add_rule("Active", "binary_sensor.test", 1, 120.0, 100.0)
    await manager.async_start()
    await hass.async_block_till_done()
    assert hass.states.get("light.test").state == "on"

    notifications = async_mock_service(hass, "notify", "mobile_app_phone")
    await hass.async_block_till_done()
    assert len(notifications) == 1
    assert notifications[0].data["message"].startswith("Active · active since")

    unrelated = async_mock_service(hass, "notify", "unrelated")
    await hass.async_block_till_done()
    assert not unrelated
    assert len(notifications) == 1


async def test_unchanged_rule_sends_no_periodic_notifications(
    hass: HomeAssistant, manager: RuleManager, stateful_light: list[ServiceCall], freezer: FrozenDateTimeFactory
) -> None:
    manager.notification_services = ["mobile_app_phone"]
    notifications = async_mock_service(hass, "notify", "mobile_app_phone")
    hass.states.async_set("binary_sensor.test", "on")
    await manager.async_add_rule("Active", "binary_sensor.test", 1, 120.0, 100.0)
    await manager.async_start()
    await hass.async_block_till_done()

    # Drive real Home Assistant timer callbacks at one-minute intervals for an entire day.
    for _ in range(24 * 60):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()

    assert len(notifications) == 1
    assert notifications[-1].data["message"].startswith("Active · active since")
    assert len(stateful_light) == 1

    notifications.clear()
    hass.states.async_set("binary_sensor.test", "off")
    await hass.async_block_till_done()
    assert len(notifications) == 1
    assert notifications[0].data["message"] == "clear_notification"

    # An idle day consumes no additional pushes after clearing the tagged notification.
    for _ in range(24 * 60):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()

    assert len(notifications) == 1
