"""Entity-component core: entities are ids, components are data, systems hold behaviour."""
from .registry import Registry
from .spatial import SpatialGrid

__all__ = ["Registry", "SpatialGrid"]
