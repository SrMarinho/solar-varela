"""Minimal Entity-Component-System world.

Entities are plain string ids. Components are dataclasses registered by name so the
whole world can be serialized to JSON and rebuilt (snapshots and replay). The world
holds data only; behaviour lives in systems.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from typing import Any, ClassVar, TypeVar, cast

EntityId = str


class Component:
    """Marker base for components. Subclasses must be dataclasses."""

    registry: ClassVar[dict[str, type[Component]]] = {}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        Component.registry[cls.__name__] = cls


C = TypeVar("C", bound=Component)
C2 = TypeVar("C2", bound=Component)


class World:
    def __init__(self) -> None:
        self._stores: dict[type[Component], dict[EntityId, Component]] = {}
        self._entities: set[EntityId] = set()

    # -- entities ---------------------------------------------------------
    def create(self, entity: EntityId, *components: Component) -> EntityId:
        if entity in self._entities:
            raise ValueError(f"entity already exists: {entity}")
        self._entities.add(entity)
        for component in components:
            self.add(entity, component)
        return entity

    def destroy(self, entity: EntityId) -> None:
        self._entities.discard(entity)
        for store in self._stores.values():
            store.pop(entity, None)

    def exists(self, entity: EntityId) -> bool:
        return entity in self._entities

    # -- components -------------------------------------------------------
    def add(self, entity: EntityId, component: Component) -> None:
        if entity not in self._entities:
            raise KeyError(f"unknown entity: {entity}")
        self._stores.setdefault(type(component), {})[entity] = component

    def remove(self, entity: EntityId, kind: type[Component]) -> None:
        self._stores.get(kind, {}).pop(entity, None)

    def get(self, entity: EntityId, kind: type[C]) -> C:
        return cast(C, self._stores[kind][entity])

    def try_get(self, entity: EntityId, kind: type[C]) -> C | None:
        return cast("C | None", self._stores.get(kind, {}).get(entity))

    def has(self, entity: EntityId, kind: type[Component]) -> bool:
        return entity in self._stores.get(kind, {})

    # -- queries ----------------------------------------------------------
    def query(self, kind: type[C]) -> Iterator[tuple[EntityId, C]]:
        for entity, component in sorted(self._stores.get(kind, {}).items()):
            yield entity, cast(C, component)

    def query2(self, a: type[C], b: type[C2]) -> Iterator[tuple[EntityId, C, C2]]:
        store_b = self._stores.get(b, {})
        for entity, comp_a in self.query(a):
            comp_b = store_b.get(entity)
            if comp_b is not None:
                yield entity, comp_a, cast(C2, comp_b)

    # -- serialization ----------------------------------------------------
    def to_dict(self) -> dict[str, dict[str, dict[str, Any]]]:
        data: dict[str, dict[str, dict[str, Any]]] = {e: {} for e in sorted(self._entities)}
        for kind, store in self._stores.items():
            for entity, component in store.items():
                data[entity][kind.__name__] = dataclasses.asdict(cast(Any, component))
        return data

    @classmethod
    def from_dict(cls, data: dict[str, dict[str, dict[str, Any]]]) -> World:
        world = cls()
        for entity, components in data.items():
            world.create(entity)
            for name, fields in components.items():
                kind = Component.registry[name]
                world.add(entity, _build(kind, fields))
        return world


def _build(kind: type[Component], fields: dict[str, Any]) -> Component:
    return kind(**{key: _freeze(value) for key, value in fields.items()})


def _freeze(value: Any) -> Any:
    if isinstance(value, list | tuple):
        return tuple(_freeze(item) for item in value)
    return value
