"""
Tag Registry Module
Manages all sensor tag metadata and provides lookup functionality
"""
import yaml
from typing import Dict, List, Optional
from pathlib import Path


class Tag:
    """Represents a single sensor tag with its metadata"""

    def __init__(self, id: str, name: str, description: str, unit: str,
                 equipment: str, min_val: float, max_val: float,
                 normal_range: List[float], type: str = 'analog',
                 noise_std: float = 0.1, response_time: float = 1.0):
        self.id = id
        self.name = name
        self.description = description
        self.unit = unit
        self.equipment = equipment
        self.min_val = min_val
        self.max_val = max_val
        self.normal_range = tuple(normal_range)
        self.type = type  # analog, digital, state
        self.noise_std = noise_std
        self.response_time = response_time

    def is_digital(self) -> bool:
        """Check if tag is digital (binary)"""
        return self.type == 'digital'

    def is_in_normal_range(self, value: float) -> bool:
        """Check if value is within normal operating range"""
        return self.normal_range[0] <= value <= self.normal_range[1]

    def clamp(self, value: float) -> float:
        """Clamp value to sensor min/max limits"""
        return max(self.min_val, min(self.max_val, value))

    def __repr__(self):
        return f"Tag({self.id}: {self.name} [{self.unit}])"


class TagRegistry:
    """Central registry for all sensor tags"""

    def __init__(self):
        self.tags: Dict[str, Tag] = {}
        self._tags_by_equipment: Dict[str, List[Tag]] = {}

    @classmethod
    def from_yaml(cls, yaml_path: str) -> 'TagRegistry':
        """Load tag definitions from YAML configuration file"""
        registry = cls()

        with open(yaml_path, 'r') as f:
            config = yaml.safe_load(f)

        for tag_config in config['tags']:
            tag = Tag(**tag_config)
            registry.register_tag(tag)

        return registry

    def register_tag(self, tag: Tag):
        """Register a tag in the registry"""
        self.tags[tag.id] = tag

        # Index by equipment
        if tag.equipment not in self._tags_by_equipment:
            self._tags_by_equipment[tag.equipment] = []
        self._tags_by_equipment[tag.equipment].append(tag)

    def get_tag(self, tag_id: str) -> Optional[Tag]:
        """Get tag by ID"""
        return self.tags.get(tag_id)

    def get_tags_by_equipment(self, equipment: str) -> List[Tag]:
        """Get all tags for a specific equipment"""
        return self._tags_by_equipment.get(equipment, [])

    def get_all_tag_ids(self) -> List[str]:
        """Get list of all tag IDs in order"""
        return list(self.tags.keys())

    def get_analog_tags(self) -> List[Tag]:
        """Get all analog (continuous) tags"""
        return [tag for tag in self.tags.values() if not tag.is_digital()]

    def get_digital_tags(self) -> List[Tag]:
        """Get all digital (binary) tags"""
        return [tag for tag in self.tags.values() if tag.is_digital()]

    def validate_reading(self, tag_id: str, value: float) -> bool:
        """Validate if a reading is within sensor physical limits"""
        tag = self.get_tag(tag_id)
        if tag is None:
            return False
        return tag.min_val <= value <= tag.max_val

    def __len__(self):
        return len(self.tags)

    def __repr__(self):
        return f"TagRegistry({len(self.tags)} tags)"


if __name__ == "__main__":
    # Test the tag registry
    import os

    # Get the config path relative to this file
    current_dir = Path(__file__).parent.parent
    config_path = current_dir / "config" / "tags.yaml"

    registry = TagRegistry.from_yaml(str(config_path))
    print(f"Loaded {len(registry)} tags")

    # Show some examples
    print("\nReactor tags:")
    reactor_tags = registry.get_tags_by_equipment("Reactor_R101")
    for tag in reactor_tags[:5]:
        print(f"  {tag}")

    print(f"\nDigital tags: {len(registry.get_digital_tags())}")
    print(f"Analog tags: {len(registry.get_analog_tags())}")
