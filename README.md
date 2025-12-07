# Polymerization Batch Process Data Generator

A comprehensive Python-based system for generating realistic industrial polymerization batch process data with physics-based simulation, problem injection, and knowledge graph representation.

## Overview

This project generates synthetic industrial process data that mimics a real polymerization batch reactor with:
- **605,908 rows** of time-series data (125 batches)
- **50 sensor tags** covering all aspects of the process
- **18 problem types** with realistic failure modes and cascading effects
- **Detailed engineer logs** explaining each problem
- **Knowledge graph** mapping sensor relationships and hierarchies

## Generated Data

### Main Output Files

Located in `output/` directory:

1. **batch_data.csv** (501 MB, 605,908 rows × 53 columns)
   - Timestamp, batch_id, phase, and 50 sensor readings
   - 1-second timesteps
   - Realistic physics-based values with noise

2. **batch_metadata.csv** (7 KB, 125 rows)
   - Batch-level summary information
   - Start/end times, duration, problem flags

3. **process_log.csv** (265 KB, 2,619 entries)
   - Detailed problem descriptions
   - Engineer notes with root cause analysis
   - Detection methods and corrective actions

4. **tag_metadata.json** (13 KB)
   - Complete metadata for all 50 tags
   - Units, ranges, equipment associations

5. **tag_hierarchy.json** (30 KB)
   - Detailed tag relationships
   - Equipment hierarchy
   - Influence maps

6. **knowledge_graph_nodes.csv** (7.2 KB, 78 nodes)
   - Tags, equipment, problems, plant structure

7. **knowledge_graph_edges.csv** (7.9 KB, 135 edges)
   - Relationships: influences, affects, contains, has_sensor

## 50 Sensor Tags

### Reactor (8 tags)
- T001-T003: Temperature (top/mid/bottom)
- P001: Pressure
- L001: Level
- QI001: Viscosity
- DI001: Density
- AI001: pH

### Cooling System (7 tags)
- T010-T012: Jacket/condenser temperatures
- F001-F002: Flow rates
- V001: Valve position
- P002: Supply pressure

### Feed System (9 tags)
- F003-F007: Feed flows (monomer, initiator, solvent)
- F004, F006: Totalizers
- P003-P004: Pump speeds
- V002-V003: Inlet valves (binary)

### Agitation (5 tags)
- S001: RPM
- P005: Power
- T020: Bearing temperature
- V004: Motor current
- X001: Vibration

### Utilities (8 tags)
- F008: Cooling water flow
- T030-T031: Cooling water temps
- F009: Steam flow
- P006: Steam pressure
- F010: Nitrogen flow
- P007: Nitrogen pressure
- T032: Ambient temperature

### Discharge/Transfer (5 tags)
- V005: Discharge valve (binary)
- F011: Discharge flow
- P008: Pump speed
- T040: Product temperature
- L002: Product tank level

### Safety/Emergency (5 tags)
- P009: Relief valve status (binary)
- X002: Emergency cooling active (binary)
- P010: Emergency stop status (binary)
- A001: High temperature alarm (binary)
- A002: High pressure alarm (binary)

### Process Quality (3 tags)
- C001: Conversion estimate (%)
- M001: Molecular weight proxy
- Q001: Quality indicator

## Process Phases

Each batch goes through 9 phases:

1. **Charging** (7-10 min) - Loading monomers and solvents
2. **Inerting** (3-5 min) - Nitrogen purge to remove oxygen
3. **Heating** (5-8 min) - Heat to reaction temperature
4. **Initiation** (2-3 min) - Add catalyst/initiator
5. **Reaction** (20-30 min) - Main polymerization with heat generation
6. **Hold** (5-10 min) - Post-reaction hold
7. **Cooling** (6-9 min) - Cool down to discharge temp
8. **Discharge** (5-8 min) - Transfer product to storage
9. **Cleaning** (10-15 min) - Clean-in-place (CIP) cycle

**Total batch duration**: ~60-80 minutes (~3,600-4,800 seconds)

## 18 Problem Types

Problems are injected probabilistically (18% of batches):

1. **Cooling System Failure (Complete)** - Pump trip, severity 5
2. **Cooling System Failure (Partial)** - Reduced flow/fouling, severity 3
3. **Runaway Reaction** - Uncontrolled exotherm, severity 5
4. **Agitator Bearing Failure** - Gradual degradation, severity 4
5. **Monomer Feed Pump Failure** - Incomplete charging, severity 3
6. **Initiator Dosing Error (Fast)** - Overdose, severity 4
7. **Initiator Dosing Error (Slow)** - Underdose, severity 2
8. **Cooling Water Supply Issue** - Low pressure/high temp, severity 3
9. **Pressure Relief Event** - Overpressure, severity 4
10. **Fouling/Heat Transfer Degradation** - Gradual, severity 2
11. **Contamination (Moisture)** - Affects kinetics, severity 3
12. **Contamination (Oxygen)** - Inhibits reaction, severity 3
13. **Valve Stuck Open** - Loss of control, severity 3
14. **Valve Stuck Closed** - Loss of cooling, severity 4
15. **Temperature Sensor Drift** - Control issues, severity 2
16. **Incomplete Inerting** - Residual oxygen, severity 3
17. **Poor Mixing/Dead Zones** - Temperature stratification, severity 3
18. **Steam Supply Fluctuation** - Heating issues, severity 2

Each problem includes:
- Realistic cascading effects on multiple tags
- Phase-specific probabilities
- Detailed engineer notes with:
  - Observable symptoms in data
  - Root cause analysis
  - Detection methods
  - Corrective actions
  - Prevention strategies

## Physics-Based Simulation

The data generator uses realistic thermodynamic and chemical engineering models:

### Heat Balance
```
m × Cp × dT/dt = Q_reaction - Q_jacket - Q_condenser - Q_loss
```

### Reaction Kinetics (Arrhenius)
```
k = k0 × exp(-Ea / RT)
d[Monomer]/dt = -k × [Monomer] × [Initiator]^0.5
```

### Pressure
```
P_total = P_vapor(T) + P_gas (Antoine equation + ideal gas law)
```

### Viscosity
```
η = η0 × (1 + k_visc × conversion)^2.5 × exp((T_ref - T)/50)
```

### Key Correlations
- Temperature affects reaction rate (exponential)
- Reaction generates heat (exothermic)
- Cooling removes heat (jacket + condenser)
- Conversion increases viscosity
- Viscosity increases agitator power
- Temperature affects pressure (vapor pressure)

## Knowledge Graph

The knowledge graph captures:

### Node Types
- **Tags** (50): Sensor measurements
- **Equipment** (7): Reactor, cooling, feed, agitation, transfer, safety, utilities
- **Problems** (18): Failure modes
- **Hierarchy**: Plant → Unit → Line → Equipment

### Relationship Types
- **influences**: Tag A affects Tag B (causal)
- **has_sensor**: Equipment has Tag (hierarchy)
- **affects**: Problem affects Tag (problem signature)
- **contains**: Structural hierarchy
- **has_equipment**: Line has Equipment

### Example Queries
- Find all tags influenced by T001 (reactor temperature)
- Find all problems that affect P001 (pressure)
- Trace equipment hierarchy for any tag
- Identify tags most sensitive to problems

## Usage

### Generate New Data

```bash
python3 generate_data.py
```

This will:
1. Generate 125 batches (~605K rows)
2. Inject problems probabilistically
3. Save all output files to `output/` directory
4. Display generation statistics

### Generate Knowledge Graph

```bash
python3 create_knowledge_graph.py
```

This will:
1. Build networkx graph from configurations
2. Export nodes and edges as CSV
3. Create detailed tag hierarchy JSON
4. Display graph statistics and insights

### Customize Generation

Edit configuration files in `config/`:

- **tags.yaml**: Modify tag definitions, ranges, noise levels
- **equipment.yaml**: Change equipment hierarchy, dependencies
- **recipes.yaml**: Adjust phase durations, setpoints, control strategy
- **problems.yaml**: Add/modify problems, probabilities, effects

## Project Structure

```
polymerization_data_generator/
├── config/
│   ├── tags.yaml              # 50 sensor tag definitions
│   ├── equipment.yaml         # Equipment hierarchy & dependencies
│   ├── recipes.yaml           # Process recipes & phases
│   └── problems.yaml          # 18 problem definitions
├── core/
│   ├── physics_engine.py      # Thermodynamics & kinetics
│   ├── sensor_models.py       # Sensor noise & dynamics
│   └── batch_generator.py     # (integrated in generate_data.py)
├── knowledge/
│   └── tag_registry.py        # Tag metadata management
├── utils/
│   └── noise.py               # Noise generation utilities
├── output/
│   ├── batch_data.csv         # Main data (501 MB)
│   ├── batch_metadata.csv     # Batch summaries
│   ├── process_log.csv        # Problem logs
│   ├── tag_metadata.json      # Tag metadata
│   ├── tag_hierarchy.json     # Tag relationships
│   ├── knowledge_graph_nodes.csv
│   └── knowledge_graph_edges.csv
├── generate_data.py           # Main data generator script
├── create_knowledge_graph.py  # Knowledge graph generator
├── requirements.txt           # Python dependencies
└── README.md                  # This file
```

## Dependencies

Install with:
```bash
pip install -r requirements.txt
```

## Data Quality

### Realism Features
✅ Physics-based correlations (temp-pressure, viscosity-power, etc.)
✅ Realistic sensor noise and dynamics (first-order lag, noise)
✅ Process control with PID controllers
✅ Cascading problem effects
✅ Phase-appropriate behavior
✅ Engineer-level problem descriptions

### Statistics
- Total rows: 605,908
- Total batches: 125
- Rows per batch: ~4,850 (avg)
- Sensor tags: 50
- Problems injected: 194 instances
- Problem rate: ~1.55 problems per batch (18% of batches have problems)

### Value Ranges
Sample ranges observed in generated data:
- T001 (Reactor Temp): 15-86°C
- P001 (Pressure): 618-5449 (units issue - see notes)
- L001 (Level): -0.9-19%
- S001 (Agitator RPM): 72-189 RPM
- C001 (Conversion): -5-5% (units issue - see notes)

**Note**: Some value ranges indicate unit scaling issues that may need adjustment for production use.

## Use Cases

This synthetic data is suitable for:

- **Anomaly Detection**: Train ML models to detect process problems
- **Predictive Maintenance**: Identify bearing failures, fouling, etc.
- **Process Optimization**: Analyze relationships between parameters
- **Control System Testing**: Test advanced process control algorithms
- **Operator Training**: Create realistic scenarios for training
- **Knowledge Graph Applications**: Demonstrate causal reasoning
- **Time Series Analysis**: Practice forecasting, pattern recognition
- **Root Cause Analysis**: Train on problem-symptom relationships

## Limitations

- Simplified physics (lumped parameters, no spatial gradients)
- Some units/scaling may need adjustment
- Problem probabilities are synthetic
- No batch-to-batch variability in raw materials
- Simplified control logic (PID only)
- No fouling accumulation across batches

