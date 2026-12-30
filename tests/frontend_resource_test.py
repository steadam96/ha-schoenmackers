"""Regression tests for automatic Lovelace resource registration."""

import asyncio
import json
from pathlib import Path
import sys
import tempfile
import types
from types import SimpleNamespace

from _pkg import load_package
import ha_stubs

ha_stubs.install()
load_package()

START_CALLBACKS = []
EXTRA_JS_URLS = []
EXECUTOR_JOBS = []


class FakeResourceStorageCollection:
    """Small stand-in for Home Assistant's storage resource collection."""

    def __init__(self, items=None):
        self.items = list(items or [])
        self.loaded = False
        self.get_info_calls = 0
        self.created = []
        self.updated = []

    async def async_get_info(self):
        self.get_info_calls += 1
        self.loaded = True
        return {"resources": len(self.items)}

    def async_items(self):
        assert self.loaded, "async_get_info must load the collection first"
        return list(self.items)

    async def async_create_item(self, data):
        item = {"id": f"resource-{len(self.items) + 1}", "url": data["url"], "type": data["res_type"]}
        self.items.append(item)
        self.created.append(data)
        return item

    async def async_update_item(self, item_id, updates):
        item = next(item for item in self.items if item["id"] == item_id)
        if "url" in updates:
            item["url"] = updates["url"]
        if "res_type" in updates:
            item["type"] = updates["res_type"]
        self.updated.append((item_id, updates))
        return item


class FakeStaticPathConfig:
    def __init__(self, url_path, path, cache_headers):
        self.url_path = url_path
        self.path = path
        self.cache_headers = cache_headers


class FakeHTTP:
    def __init__(self):
        self.paths = []

    async def async_register_static_paths(self, paths):
        self.paths.extend(paths)


async def _async_add_executor_job(func, *args):
    EXECUTOR_JOBS.append(func.__name__)
    return await asyncio.to_thread(func, *args)


def _module(name, **attrs):
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    sys.modules[name] = module
    parent, _, child = name.rpartition(".")
    if parent in sys.modules:
        setattr(sys.modules[parent], child, module)
    return module


def _add_extra_js_url(_hass, url):
    EXTRA_JS_URLS.append(url)


def _async_at_started(_hass, callback):
    START_CALLBACKS.append(callback)
    return lambda: None


_module(
    "homeassistant.components.frontend",
    add_extra_js_url=_add_extra_js_url,
)
_module(
    "homeassistant.components.http",
    StaticPathConfig=FakeStaticPathConfig,
)
_module("homeassistant.components.lovelace")
_module(
    "homeassistant.components.lovelace.const",
    LOVELACE_DATA="lovelace",
    MODE_YAML="yaml",
)
_module(
    "homeassistant.components.lovelace.resources",
    ResourceStorageCollection=FakeResourceStorageCollection,
)
_module(
    "homeassistant.helpers.start",
    async_at_started=_async_at_started,
)

from custom_components.schoenmackers import frontend  # noqa: E402

CARD_PATH = Path(frontend.__file__).parent / "www" / "schoenmackers-waste-card.js"
RESOURCE_URL = frontend._build_resource_url(CARD_PATH)

# Catch version drift between HACS metadata and the resource cache-buster.
MANIFEST_PATH = CARD_PATH.parent.parent / "manifest.json"
MANIFEST_VERSION = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))["version"]
assert frontend.VERSION == MANIFEST_VERSION, (
    f"const.VERSION ({frontend.VERSION}) must match manifest.json "
    f"version ({MANIFEST_VERSION})"
)
assert RESOURCE_URL.startswith(f"{frontend.CARD_URL}?v={MANIFEST_VERSION}-"), (
    "Lovelace resource URL must use the installed integration version"
)


async def main():
    START_CALLBACKS.clear()
    resources = FakeResourceStorageCollection()
    hass = SimpleNamespace(
        data={"lovelace": SimpleNamespace(resource_mode="storage", resources=resources)},
        http=FakeHTTP(),
        async_add_executor_job=_async_add_executor_job,
    )

    await frontend.async_setup_frontend(hass)
    assert len(hass.http.paths) == 1
    assert hass.http.paths[0].url_path == frontend.CARD_URL
    assert hass.http.paths[0].cache_headers is False
    assert len(START_CALLBACKS) == 1
    assert EXECUTOR_JOBS == ["is_file", "_build_resource_url"]

    # A content-derived cache key changes whenever the JS file changes,
    # even if the integration/manifest version stays the same.
    with tempfile.TemporaryDirectory() as temp_dir:
        test_file = Path(temp_dir) / "card.js"
        test_file.write_text("customElements.define('first-card', class {});", encoding="utf-8")
        first_url = frontend._build_resource_url(test_file)
        test_file.write_text("customElements.define('second-card', class {});", encoding="utf-8")
        second_url = frontend._build_resource_url(test_file)
        assert first_url != second_url
        assert first_url.startswith(f"{frontend.CARD_URL}?v={frontend.VERSION}-")
        assert second_url.startswith(f"{frontend.CARD_URL}?v={frontend.VERSION}-")

    # The registration runs only after HA has fired its started callback.
    await START_CALLBACKS.pop()(hass)
    assert resources.get_info_calls == 1
    assert resources.created == [{"res_type": "module", "url": RESOURCE_URL}]
    assert resources.items[0]["type"] == "module"

    # Re-running setup updates nothing and never creates a duplicate.
    await frontend._async_register_lovelace_resource(hass)
    assert len(resources.items) == 1
    assert len(resources.created) == 1
    assert not resources.updated

    # A previous manually-added URL is upgraded in place, not duplicated.
    old_resources = FakeResourceStorageCollection(
        [{"id": "manual", "url": f"{frontend.CARD_URL}?v=0.5.53", "type": "js"}]
    )
    old_hass = SimpleNamespace(
        data={"lovelace": SimpleNamespace(resource_mode="storage", resources=old_resources)},
        async_add_executor_job=_async_add_executor_job,
    )
    await frontend._async_register_lovelace_resource(old_hass)
    assert old_resources.items == [
        {"id": "manual", "url": RESOURCE_URL, "type": "module"}
    ]
    assert len(old_resources.created) == 0
    assert old_resources.updated == [
        ("manual", {"url": RESOURCE_URL, "res_type": "module"})
    ]

    # YAML resources are read-only and must be declared in configuration.yaml.
    yaml_hass = SimpleNamespace(
        data={
            "lovelace": SimpleNamespace(
                resource_mode="yaml",
                resources=SimpleNamespace(async_items=lambda: []),
            )
        },
        async_add_executor_job=_async_add_executor_job,
    )
    EXTRA_JS_URLS.clear()
    await frontend._async_register_lovelace_resource(yaml_hass)
    assert EXTRA_JS_URLS == []

    # Preserve a pre-existing YAML declaration without warning/fallback.
    yaml_hass.data["lovelace"].resources.async_items = lambda: [
        {"url": RESOURCE_URL, "type": "module"}
    ]
    await frontend._async_register_lovelace_resource(yaml_hass)
    assert EXTRA_JS_URLS == []

    print("OK: Lovelace resource is auto-added, version-updated, deduplicated and YAML-safe")


asyncio.run(main())
