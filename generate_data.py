"""
Main Data Generation Script
Generates comprehensive polymerization batch process data
"""
import numpy as np
import pandas as pd
import yaml
from datetime import datetime, timedelta
from pathlib import Path
from tqdm import tqdm
import sys
import json

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from knowledge.tag_registry import TagRegistry, Tag
from core.physics_engine import PhysicsEngine
from utils.noise import NoiseGenerator


class ReactorState:
    """Holds current state of the reactor and all equipment"""
    def __init__(self):
        # Reactor
        self.temp_top = 25.0
        self.temp_mid = 25.0
        self.temp_bottom = 25.0
        self.pressure = 1.01
        self.level = 0.0
        self.viscosity = 1.5
        self.density = 0.95
        self.pH = 7.0

        # Composition
        self.monomer_conc = 0.0
        self.initiator_conc = 0.0
        self.conversion = 0.0
        self.molecular_weight_proxy = 1.0
        self.quality = 1.0

        # Cooling
        self.jacket_inlet_temp = 15.0
        self.jacket_outlet_temp = 15.0
        self.jacket_flow = 0.0
        self.jacket_valve_pos = 0.0
        self.condenser_inlet_temp = 25.0
        self.condenser_flow = 0.0
        self.cooling_supply_pressure = 4.0

        # Feed
        self.monomer_feed_flow = 0.0
        self.monomer_total = 0.0
        self.monomer_pump_speed = 0.0
        self.initiator_feed_flow = 0.0
        self.initiator_total = 0.0
        self.initiator_pump_speed = 0.0
        self.solvent_feed_flow = 0.0
        self.monomer_valve = 0
        self.initiator_valve = 0

        # Agitation
        self.agitator_rpm = 0.0
        self.agitator_power = 0.0
        self.bearing_temp = 25.0
        self.motor_current = 0.0
        self.vibration = 1.0

        # Utilities
        self.cooling_water_flow = 10.0
        self.cooling_water_supply_temp = 15.0
        self.cooling_water_return_temp = 20.0
        self.steam_flow = 0.0
        self.steam_pressure = 7.0
        self.nitrogen_flow = 0.0
        self.nitrogen_pressure = 5.0
        self.ambient_temp = 22.0

        # Discharge
        self.discharge_valve = 0
        self.discharge_flow = 0.0
        self.discharge_pump_speed = 0.0
        self.product_temp = 25.0
        self.product_tank_level = 10.0

        # Safety
        self.relief_valve_status = 0
        self.emergency_cooling_active = 0
        self.emergency_stop_status = 0
        self.high_temp_alarm = 0
        self.high_pressure_alarm = 0

    def to_dict(self) -> dict:
        """Convert state to dictionary for sensor readings"""
        return {
            'T001': self.temp_top,
            'T002': self.temp_mid,
            'T003': self.temp_bottom,
            'P001': self.pressure,
            'L001': self.level,
            'QI001': self.viscosity,
            'DI001': self.density,
            'AI001': self.pH,
            'T010': self.jacket_inlet_temp,
            'T011': self.jacket_outlet_temp,
            'F001': self.jacket_flow,
            'V001': self.jacket_valve_pos,
            'T012': self.condenser_inlet_temp,
            'F002': self.condenser_flow,
            'P002': self.cooling_supply_pressure,
            'F003': self.monomer_feed_flow,
            'F004': self.monomer_total,
            'P003': self.monomer_pump_speed,
            'F005': self.initiator_feed_flow,
            'F006': self.initiator_total,
            'P004': self.initiator_pump_speed,
            'F007': self.solvent_feed_flow,
            'V002': self.monomer_valve,
            'V003': self.initiator_valve,
            'S001': self.agitator_rpm,
            'P005': self.agitator_power,
            'T020': self.bearing_temp,
            'V004': self.motor_current,
            'X001': self.vibration,
            'F008': self.cooling_water_flow,
            'T030': self.cooling_water_supply_temp,
            'T031': self.cooling_water_return_temp,
            'F009': self.steam_flow,
            'P006': self.steam_pressure,
            'F010': self.nitrogen_flow,
            'P007': self.nitrogen_pressure,
            'T032': self.ambient_temp,
            'V005': self.discharge_valve,
            'F011': self.discharge_flow,
            'P008': self.discharge_pump_speed,
            'T040': self.product_temp,
            'L002': self.product_tank_level,
            'P009': self.relief_valve_status,
            'X002': self.emergency_cooling_active,
            'P010': self.emergency_stop_status,
            'A001': self.high_temp_alarm,
            'A002': self.high_pressure_alarm,
            'C001': max(0, self.conversion * 100),
            'M001': self.molecular_weight_proxy,
            'Q001': self.quality
        }


class SimplePIDController:
    """Simple PID controller"""
    def __init__(self, kp, ki, kd, output_limits=(0, 100)):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.output_limits = output_limits
        self.integral = 0
        self.last_error = 0

    def calculate(self, setpoint, process_value, dt):
        error = setpoint - process_value
        self.integral += error * dt
        self.integral = np.clip(self.integral, -100, 100)
        derivative = (error - self.last_error) / dt if dt > 0 else 0
        output = self.kp * error + self.ki * self.integral + self.kd * derivative
        self.last_error = error
        return np.clip(output, *self.output_limits)

    def reset(self):
        self.integral = 0
        self.last_error = 0


class ProblemSimulator:
    """Simulates process problems"""
    def __init__(self, problems_config):
        self.problems = problems_config
        self.active_problems = []
        self.problem_log = []

    def inject_problem(self, phase_name, current_time, batch_id):
        """Randomly inject a problem based on phase"""
        # Check probability
        for problem in self.problems:
            phase_prob = problem['probability_by_phase'].get(phase_name, 0.0)
            if np.random.random() < phase_prob:
                self.active_problems.append({
                    'problem': problem,
                    'start_time': current_time,
                    'batch_id': batch_id,
                    'phase': phase_name
                })
                return problem
        return None

    def apply_problems(self, state, phase_name):
        """Apply effects of active problems"""
        for active in self.active_problems:
            problem = active['problem']
            for effect in problem['effects']:
                self._apply_effect(state, effect)

    def _apply_effect(self, state, effect):
        """Apply a single problem effect"""
        tag = effect['tag']
        effect_type = effect['type']

        # Map tag to state attribute (simplified)
        attr_map = {
            'F001': 'jacket_flow',
            'T001': 'temp_top',
            'P001': 'pressure',
            'S001': 'agitator_rpm',
            'F005': 'initiator_feed_flow',
            'V001': 'jacket_valve_pos',
            'P002': 'cooling_supply_pressure',
            'T030': 'cooling_water_supply_temp',
            'T020': 'bearing_temp',
            'F003': 'monomer_feed_flow',
            'A001': 'high_temp_alarm',
            'A002': 'high_pressure_alarm',
            'P009': 'relief_valve_status'
        }

        attr = attr_map.get(tag)
        if not attr:
            return

        current_value = getattr(state, attr, 0)

        if effect_type == 'set_value':
            setattr(state, attr, effect['value'])
        elif effect_type == 'reduce':
            setattr(state, attr, current_value * effect['magnitude'])
        elif effect_type == 'increase':
            setattr(state, attr, current_value * effect['magnitude'])
        elif effect_type == 'activate':
            setattr(state, attr, 1)

    def get_log_entries(self):
        """Get problem log entries"""
        entries = []
        for active in self.active_problems:
            entries.append({
                'batch_id': active['batch_id'],
                'problem_id': active['problem']['id'],
                'problem_type': active['problem']['name'],
                'severity': active['problem']['severity'],
                'phase': active['phase'],
                'start_time': active['start_time'],
                'engineer_notes': active['problem']['engineer_notes']
            })
        return entries


class BatchGenerator:
    """Generates a single batch"""
    def __init__(self, config_dir):
        self.config_dir = Path(config_dir)

        # Load configurations
        with open(self.config_dir / 'recipes.yaml') as f:
            recipe_config = yaml.safe_load(f)
            self.recipe = recipe_config['recipes']['standard_polymerization']
            self.reactor_config = recipe_config.get('reactor_constants', {})
            self.kinetics = recipe_config.get('reaction_kinetics', {})

        with open(self.config_dir / 'problems.yaml') as f:
            problems_config = yaml.safe_load(f)
            self.problems = problems_config['problems']

        # Initialize components
        self.physics = PhysicsEngine(self.reactor_config)
        self.problem_sim = ProblemSimulator(self.problems)

        # Controllers
        self.temp_controller = SimplePIDController(5.0, 0.5, 1.0, (0, 100))
        self.pressure_controller = SimplePIDController(10.0, 1.0, 2.0, (0, 100))

        # Track cumulative batches for equipment degradation
        self.cumulative_batches = 0
        self.sensor_drift = {}

    def generate_batch(self, batch_id, inject_problems=False, start_timestamp=None):
        """Generate data for one batch

        Args:
            batch_id: Batch identifier number
            inject_problems: Whether to inject problems into this batch
            start_timestamp: Starting timestamp for the batch (if None, calculated from batch_id)
        """
        state = ReactorState()
        data_rows = []

        self.cumulative_batches += 1

        # Degrade heat transfer coefficient (fouling)
        fouling_factor = 0.0005 * self.cumulative_batches
        self.physics.U_current = self.physics.U_nominal * (1 - fouling_factor)

        # Accumulate sensor drift
        for tag_id in ['T001', 'P001', 'F001', 'L001']:
            if tag_id not in self.sensor_drift:
                self.sensor_drift[tag_id] = 0.0
            self.sensor_drift[tag_id] += 0.01 * np.random.randn()

        # Batch variability
        self.raw_material_quality = np.random.uniform(0.96, 0.995)
        self.ambient_base = np.random.uniform(15, 28)
        self.pump_efficiency = np.random.uniform(0.92, 0.98)

        # Operator intervention (15% probability)
        self.operator_intervention = np.random.random() < 0.15
        self.operator_acted = False

        state.ambient_temp = self.ambient_base

        # Use provided timestamp or calculate from batch_id (legacy behavior)
        if start_timestamp is None:
            timestamp = datetime(2024, 1, 1) + timedelta(days=batch_id * 2)
        else:
            timestamp = start_timestamp
        dt = 1.0  # 1 second timestep

        # Iterate through phases
        for phase_config in self.recipe['phases']:
            phase_name = list(phase_config.keys())[0]
            phase = phase_config[phase_name]

            # Determine phase duration
            duration = np.random.uniform(*phase['duration_range'])
            phase_end_time = timestamp + timedelta(seconds=duration)

            # Problem injection (once per phase)
            if inject_problems and np.random.random() < 0.15:
                self.problem_sim.inject_problem(phase_name, timestamp, f'BATCH_{batch_id:03d}')

            # Simulate phase
            step_count = 0
            while timestamp < phase_end_time:
                # Apply problem effects
                self.problem_sim.apply_problems(state, phase_name)

                # Update state based on phase
                self._simulate_phase(state, phase_name, phase, dt, step_count, timestamp)

                # Store data row
                row = {
                    'timestamp': timestamp,
                    'batch_id': f'BATCH_{batch_id:03d}',
                    'phase': phase_name,
                    **self._add_noise_to_readings(state.to_dict())
                }
                data_rows.append(row)

                timestamp += timedelta(seconds=dt)
                step_count += 1

        return data_rows

    def generate_maintenance_phase(self, start_timestamp, duration_seconds=600):
        """Generate maintenance/idle phase between batches for continuous timestamps

        Args:
            start_timestamp: Starting timestamp for maintenance phase
            duration_seconds: Duration of maintenance phase (default 10 minutes)

        Returns:
            list: Data rows for maintenance phase
        """
        state = ReactorState()
        data_rows = []
        dt = 1.0  # 1 second timestep
        timestamp = start_timestamp
        phase_end_time = timestamp + timedelta(seconds=duration_seconds)

        # Maintenance phase: reactor at idle, ambient conditions
        while timestamp < phase_end_time:
            # Set to idle state
            state.temp_top = 25.0 + np.random.normal(0, 0.3)
            state.temp_mid = state.temp_top + np.random.normal(0, 0.2)
            state.temp_bottom = state.temp_top + np.random.normal(0, 0.2)
            state.pressure = 1.01 + np.random.normal(0, 0.01)
            state.level = 0.0
            state.viscosity = 1.5
            state.density = 0.95
            state.pH = 7.0

            # All flows and equipment off
            state.monomer_feed_flow = 0.0
            state.initiator_feed_flow = 0.0
            state.solvent_feed_flow = 0.0
            state.jacket_flow = 0.0
            state.condenser_flow = 0.0
            state.discharge_flow = 0.0
            state.steam_flow = 0.0
            state.nitrogen_flow = 0.0
            state.agitator_rpm = 0.0
            state.agitator_power = 0.0

            # Valves closed
            state.monomer_valve = 0
            state.initiator_valve = 0
            state.discharge_valve = 0
            state.jacket_valve_pos = 0.0

            # Ambient conditions
            state.cooling_water_flow = 10.0
            state.ambient_temp = 22.0 + np.random.normal(0, 1.0)

            # Store data row
            row = {
                'timestamp': timestamp,
                'batch_id': 'MAINTENANCE',
                'phase': 'Maintenance',
                **self._add_noise_to_readings(state.to_dict())
            }
            data_rows.append(row)

            timestamp += timedelta(seconds=dt)

        return data_rows

    def _simulate_phase(self, state, phase_name, phase, dt, step, timestamp):
        """Simulate physics for current phase"""
        setpoints = phase.get('setpoints', {})

        # Seasonal and diurnal temperature variations
        day_of_year = timestamp.timetuple().tm_yday
        hour_of_day = timestamp.hour + timestamp.minute / 60

        seasonal_temp = 18.5 + 6.5 * np.sin(2 * np.pi * (day_of_year - 80) / 365)
        diurnal_variation = 3 * np.sin(2 * np.pi * (hour_of_day - 6) / 24)

        state.cooling_water_supply_temp = seasonal_temp + diurnal_variation + np.random.normal(0, 0.3)
        state.jacket_inlet_temp = state.cooling_water_supply_temp
        state.ambient_temp = self.ambient_base + 5 * np.sin(2 * np.pi * (hour_of_day - 6) / 24)

        if phase_name == 'Charging':
            state.monomer_valve = 1
            state.monomer_feed_flow = (setpoints.get('monomer_flow', 80) + np.random.normal(0, 2)) * self.pump_efficiency
            state.solvent_feed_flow = (setpoints.get('solvent_flow', 100) + np.random.normal(0, 2)) * self.pump_efficiency
            state.agitator_rpm = setpoints.get('agitator_rpm', 100)
            state.nitrogen_flow = setpoints.get('nitrogen_flow', 5)

            state.monomer_total += state.monomer_feed_flow * dt / 60
            volume_added_L = (state.monomer_feed_flow + state.solvent_feed_flow) * dt / 60
            state.level = min(setpoints.get('target_level', 70),
                            state.level + volume_added_L / 10000 * 100)

            state.temp_top = setpoints.get('reactor_temp', 25) + np.random.normal(0, 0.5)
            state.temp_mid = state.temp_top
            state.temp_bottom = state.temp_top

        elif phase_name == 'Inerting':
            state.monomer_valve = 0
            state.nitrogen_flow = setpoints.get('nitrogen_flow', 30)
            state.agitator_rpm = setpoints.get('agitator_rpm', 150)
            state.temp_top = setpoints.get('reactor_temp', 25)
            state.temp_mid = state.temp_top
            state.temp_bottom = state.temp_top

        elif phase_name == 'Heating':
            target_temp = setpoints.get('target_temp', 85)
            state.steam_flow = setpoints.get('steam_flow', 300)
            state.agitator_rpm = setpoints.get('agitator_rpm', 150)

            Q_steam = state.steam_flow * 2.0 / 3600
            mass = state.level / 100 * self.reactor_config.get('volume_total', 10000) * 0.95
            if mass > 100:
                dT = Q_steam * dt / (mass * 3.5)
                state.temp_top = min(target_temp, state.temp_top + dT)
                state.temp_mid = state.temp_top - np.random.uniform(0, 1.5)
                state.temp_bottom = state.temp_top - np.random.uniform(0, 2.5)

        elif phase_name == 'Initiation':
            state.initiator_valve = 1
            state.initiator_feed_flow = setpoints.get('initiator_flow', 2) + np.random.normal(0, 0.1)
            state.initiator_total += state.initiator_feed_flow * dt / 60
            state.initiator_conc = state.initiator_total / (state.level / 100 * 10000) if state.level > 0 else 0
            state.agitator_rpm = setpoints.get('agitator_rpm', 180)

        elif phase_name == 'Reaction':
            state.initiator_valve = 0
            state.agitator_rpm = setpoints.get('agitator_rpm', 180)

            target_temp = setpoints.get('reactor_temp', 85)

            # Operator intervention on temperature excursion
            if self.operator_intervention and not self.operator_acted:
                if state.temp_top > target_temp + 3:
                    target_temp -= 2
                    self.operator_acted = True

            state.jacket_valve_pos = self.temp_controller.calculate(target_temp, state.temp_top, dt)
            state.jacket_flow = state.jacket_valve_pos * 1.5

            volume = state.level / 100 * 10000
            if volume > 100 and state.initiator_conc > 0:
                monomer_conc = max(0, 3.0 * (1 - state.conversion) * self.raw_material_quality)
                rate = self.physics.calculate_reaction_rate(state.temp_top, monomer_conc, state.initiator_conc)
                Q_rxn = self.physics.calculate_heat_generation(rate, volume)

                Q_jacket, T_outlet = self.physics.calculate_jacket_heat_removal(
                    state.temp_top, state.jacket_inlet_temp, state.jacket_flow
                )
                state.jacket_outlet_temp = T_outlet

                mass = volume * 0.95
                state.temp_top = self.physics.update_reactor_temperature(
                    state.temp_top, Q_rxn, Q_jacket, 0, mass, dt
                )

                d_conversion = rate * dt / 3.0
                state.conversion = np.clip(state.conversion + d_conversion, 0, 0.95)

                state.temp_mid = state.temp_top - np.random.uniform(0, 0.8)
                state.temp_bottom = state.temp_top - np.random.uniform(0, 1.5)

            state.viscosity = self.physics.calculate_viscosity(state.conversion, state.temp_top)
            state.molecular_weight_proxy = 1.0 + state.conversion * 6.0
            state.quality = 0.85 + state.conversion * 0.12 if 0.85 <= state.conversion <= 0.95 else 0.75

        elif phase_name == 'Hold':
            state.agitator_rpm = setpoints.get('agitator_rpm', 150)
            target_temp = setpoints.get('reactor_temp', 85)
            state.temp_top += (target_temp - state.temp_top) * 0.1 * dt

        elif phase_name == 'Cooling':
            target_temp = setpoints.get('target_temp', 40)
            state.jacket_flow = setpoints.get('jacket_flow', 120)
            state.condenser_flow = setpoints.get('condenser_flow', 80)
            state.agitator_rpm = setpoints.get('agitator_rpm', 120)

            volume = state.level / 100 * 10000
            Q_jacket, T_outlet = self.physics.calculate_jacket_heat_removal(
                state.temp_top, state.jacket_inlet_temp, state.jacket_flow
            )
            state.jacket_outlet_temp = T_outlet
            mass = volume * 0.95
            state.temp_top = self.physics.update_reactor_temperature(
                state.temp_top, 0, Q_jacket, 0, mass, dt
            )
            state.temp_mid = state.temp_top
            state.temp_bottom = state.temp_top

        elif phase_name == 'Discharge':
            state.discharge_valve = 1
            state.discharge_pump_speed = setpoints.get('discharge_pump_speed', 60)
            state.discharge_flow = state.discharge_pump_speed * 1.5
            state.agitator_rpm = setpoints.get('agitator_rpm', 80)

            state.level = max(setpoints.get('target_level', 5),
                            state.level - state.discharge_flow * dt / (10000 * 60) * 100)
            state.product_tank_level = min(90, state.product_tank_level + state.discharge_flow * dt / (10000 * 60) * 100)

        elif phase_name == 'Cleaning':
            state.discharge_valve = 1
            state.steam_flow = setpoints.get('steam_flow', 200)
            state.agitator_rpm = setpoints.get('agitator_rpm', 100)
            state.nitrogen_flow = setpoints.get('nitrogen_flow', 10)
            state.level = max(0, state.level - 0.5 * dt / 60)

        # Update pressure
        vapor_volume = 10000 * (1 - state.level / 100)
        nitrogen_moles = state.nitrogen_flow * 50
        state.pressure = self.physics.calculate_reactor_pressure(
            state.temp_top, nitrogen_moles, max(100, vapor_volume)
        )

        # Agitator power
        state.agitator_power = self.physics.calculate_agitator_power(
            state.agitator_rpm, state.viscosity, state.level
        )
        state.motor_current = state.agitator_power * 5
        state.bearing_temp = 30 + state.agitator_power * 0.3

        # Alarms
        state.high_temp_alarm = 1 if state.temp_top > 95 else 0
        state.high_pressure_alarm = 1 if state.pressure > 4.2 else 0
        state.relief_valve_status = 1 if state.pressure > 4.5 else 0

    def _add_noise_to_readings(self, readings):
        """Add sensor noise and drift"""
        noisy = {}
        noise_levels = {
            'T': 0.3, 'P': 0.02, 'F': 0.5, 'S': 2.0,
            'L': 0.3, 'QI': 5.0, 'DI': 0.002, 'AI': 0.1,
            'V': 0.5, 'X': 0.2, 'C': 1.0, 'M': 0.1, 'Q': 0.02
        }

        for tag_id, value in readings.items():
            noise_std = next((v for k, v in noise_levels.items() if tag_id.startswith(k)), 0.1)

            if isinstance(value, (int, float)) and not tag_id[0] in ['V', 'P009', 'X002', 'P010', 'A']:
                noisy[tag_id] = value + np.random.normal(0, noise_std)

                if tag_id in self.sensor_drift:
                    noisy[tag_id] += self.sensor_drift[tag_id]

                # Physical limits
                if tag_id in ['C001', 'L001']:
                    noisy[tag_id] = max(0, noisy[tag_id])
            else:
                noisy[tag_id] = value

        return noisy


def main():
    """Main data generation function"""
    print("=" * 70)
    print("Polymerization Batch Process Data Generator")
    print("=" * 70)

    # Configuration
    config_dir = Path(__file__).parent / 'config'
    output_dir = Path(__file__).parent / 'output'
    output_dir.mkdir(exist_ok=True)

    num_batches = 125  # Target ~125 batches
    problem_rate = 0.18

    print(f"\nGenerating {num_batches} batches...")
    print(f"Problem injection rate: {problem_rate*100:.0f}%")
    print(f"Output directory: {output_dir}")

    # Initialize
    generator = BatchGenerator(config_dir)

    all_data = []
    batch_metadata = []
    problem_log = []

    # Start with continuous timestamp
    current_timestamp = datetime(2024, 1, 1, 0, 0, 0)

    # Generate batches with continuous timestamps
    for batch_id in tqdm(range(1, num_batches + 1), desc="Generating batches"):
        inject_problems = np.random.random() < problem_rate

        # Generate batch starting from current timestamp
        batch_data = generator.generate_batch(batch_id, inject_problems, start_timestamp=current_timestamp)
        all_data.extend(batch_data)

        # Metadata
        batch_metadata.append({
            'batch_id': f'BATCH_{batch_id:03d}',
            'start_time': batch_data[0]['timestamp'],
            'end_time': batch_data[-1]['timestamp'],
            'duration_seconds': len(batch_data),
            'total_rows': len(batch_data),
            'has_problem': inject_problems
        })

        # Collect problem logs
        if inject_problems:
            problem_log.extend(generator.problem_sim.get_log_entries())

        # Update current timestamp to end of batch
        current_timestamp = batch_data[-1]['timestamp'] + timedelta(seconds=1)

        # Add maintenance phase between batches (except after last batch)
        if batch_id < num_batches:
            # Random maintenance duration between 5-15 minutes
            maintenance_duration = np.random.randint(300, 900)
            maintenance_data = generator.generate_maintenance_phase(current_timestamp, maintenance_duration)
            all_data.extend(maintenance_data)

            # Update timestamp to end of maintenance phase
            current_timestamp = maintenance_data[-1]['timestamp'] + timedelta(seconds=1)

    # Convert to DataFrame
    print("\nConverting to DataFrame...")
    df = pd.DataFrame(all_data)

    print(f"\nGenerated {len(df)} rows × {len(df.columns)} columns")
    print(f"Batches: {num_batches}")
    print(f"Problems injected: {len(problem_log)}")

    # Save data
    print("\nSaving data files...")

    # Main data file
    data_file = output_dir / 'batch_data.csv'
    df.to_csv(data_file, index=False)
    print(f"  ✓ Saved: {data_file} ({len(df)} rows)")

    # Batch metadata
    metadata_df = pd.DataFrame(batch_metadata)
    metadata_file = output_dir / 'batch_metadata.csv'
    metadata_df.to_csv(metadata_file, index=False)
    print(f"  ✓ Saved: {metadata_file}")

    # Problem log
    if problem_log:
        log_df = pd.DataFrame(problem_log)
        log_file = output_dir / 'process_log.csv'
        log_df.to_csv(log_file, index=False)
        print(f"  ✓ Saved: {log_file}")

    # Tag metadata
    tag_registry = TagRegistry.from_yaml(str(config_dir / 'tags.yaml'))
    tag_metadata = {}
    for tag_id, tag in tag_registry.tags.items():
        tag_metadata[tag_id] = {
            'name': tag.name,
            'description': tag.description,
            'unit': tag.unit,
            'equipment': tag.equipment,
            'min_val': tag.min_val,
            'max_val': tag.max_val,
            'normal_range': list(tag.normal_range),
            'type': tag.type
        }

    tag_file = output_dir / 'tag_metadata.json'
    with open(tag_file, 'w') as f:
        json.dump(tag_metadata, f, indent=2)
    print(f"  ✓ Saved: {tag_file}")

    # Summary statistics
    print("\n" + "=" * 70)
    print("GENERATION SUMMARY")
    print("=" * 70)
    print(f"Total rows generated: {len(df):,}")
    print(f"Total batches: {num_batches}")
    print(f"Average rows per batch: {len(df)/num_batches:.0f}")
    print(f"Sensor tags: {len(df.columns) - 3}")  # Exclude timestamp, batch_id, phase
    print(f"Problems injected: {len(problem_log)}")
    print(f"Problem rate: {len(problem_log)/num_batches*100:.1f}%")

    # Value ranges
    print("\nSample sensor value ranges:")
    for col in ['T001', 'P001', 'L001', 'S001', 'C001']:
        if col in df.columns:
            print(f"  {col}: [{df[col].min():.2f}, {df[col].max():.2f}]")

    print("\n" + "=" * 70)
    print("✓ Data generation complete!")
    print("=" * 70)


if __name__ == "__main__":
    main()
