"""
Sensor Models Module
Simulates realistic sensor behavior including noise, dynamics, and failures
"""
import numpy as np
from typing import Optional
from ..knowledge.tag_registry import Tag
from ..utils.noise import FirstOrderFilter, NoiseGenerator


class SensorModel:
    """Models a single sensor with realistic behavior"""

    def __init__(self, tag: Tag):
        """
        Initialize sensor model

        Args:
            tag: Tag metadata
        """
        self.tag = tag
        self.filter = FirstOrderFilter(tag.response_time, dt=1.0)
        self.drift_rate = 0.0  # deg/hour or units/hour
        self.time_elapsed = 0.0  # seconds
        self.failed = False
        self.frozen_value = None

    def read(self, true_value: float, dt: float = 1.0) -> float:
        """
        Read sensor value with realistic effects

        Args:
            true_value: True process value
            dt: Time step in seconds

        Returns:
            Sensor reading
        """
        if self.failed:
            return self._simulate_failure()

        # Apply first-order lag (sensor dynamics)
        filtered = self.filter.filter(true_value)

        # Add measurement noise
        if self.tag.is_digital():
            # Digital sensors: no noise, just the value
            reading = filtered
        else:
            # Analog sensors: add Gaussian noise
            noise = NoiseGenerator.white_noise(self.tag.noise_std)
            reading = filtered + noise

        # Apply drift (cumulative)
        self.time_elapsed += dt
        drift = self.drift_rate * (self.time_elapsed / 3600.0)  # Convert to hours
        reading += drift

        # Clamp to sensor physical limits
        reading = self.tag.clamp(reading)

        # Round digital values
        if self.tag.is_digital():
            reading = round(reading)

        return reading

    def set_drift_rate(self, rate: float):
        """Set sensor drift rate (units per hour)"""
        self.drift_rate = rate

    def fail(self, mode: str = 'frozen'):
        """
        Simulate sensor failure

        Args:
            mode: Failure mode ('frozen', 'max', 'min', 'noise')
        """
        self.failed = True
        self.failure_mode = mode

        if mode == 'frozen':
            self.frozen_value = self.filter.last_output

    def repair(self):
        """Repair sensor (restore normal operation)"""
        self.failed = False
        self.frozen_value = None

    def _simulate_failure(self) -> float:
        """Simulate failed sensor reading"""
        if self.failure_mode == 'frozen':
            return self.frozen_value if self.frozen_value is not None else 0.0
        elif self.failure_mode == 'max':
            return self.tag.max_val
        elif self.failure_mode == 'min':
            return self.tag.min_val
        elif self.failure_mode == 'noise':
            # Random noise
            return np.random.uniform(self.tag.min_val, self.tag.max_val)
        else:
            return 0.0

    def reset(self):
        """Reset sensor state"""
        self.filter.reset()
        self.time_elapsed = 0.0
        self.failed = False
        self.frozen_value = None


class SensorSet:
    """Collection of all sensors in the process"""

    def __init__(self, tag_registry):
        """
        Initialize sensor set

        Args:
            tag_registry: TagRegistry instance
        """
        self.sensors = {}

        for tag_id, tag in tag_registry.tags.items():
            self.sensors[tag_id] = SensorModel(tag)

    def read_all(self, true_values: dict, dt: float = 1.0) -> dict:
        """
        Read all sensors

        Args:
            true_values: Dictionary of {tag_id: true_value}
            dt: Time step

        Returns:
            Dictionary of {tag_id: sensor_reading}
        """
        readings = {}

        for tag_id, sensor in self.sensors.items():
            true_val = true_values.get(tag_id, 0.0)
            readings[tag_id] = sensor.read(true_val, dt)

        return readings

    def get_sensor(self, tag_id: str) -> Optional[SensorModel]:
        """Get specific sensor by tag ID"""
        return self.sensors.get(tag_id)

    def reset_all(self):
        """Reset all sensors"""
        for sensor in self.sensors.values():
            sensor.reset()


if __name__ == "__main__":
    # Test sensor model
    from pathlib import Path
    from ..knowledge.tag_registry import TagRegistry

    # Load tag registry
    config_path = Path(__file__).parent.parent / "config" / "tags.yaml"
    registry = TagRegistry.from_yaml(str(config_path))

    # Create sensor for reactor temperature
    temp_tag = registry.get_tag("T001")
    sensor = SensorModel(temp_tag)

    # Simulate temperature step response
    print("Temperature sensor step response:")
    for i in range(10):
        reading = sensor.read(85.0, dt=1.0)
        print(f"t={i}s: {reading:.2f} degC")

    # Test with drift
    sensor.reset()
    sensor.set_drift_rate(0.5)  # 0.5 degC/hr drift
    print(f"\nWith drift after 1 hour: {sensor.read(85.0, dt=3600):.2f} degC")

    # Test failure
    sensor.fail(mode='frozen')
    print(f"Failed (frozen): {sensor.read(100.0):.2f} degC")
