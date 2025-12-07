"""
Physics Engine Module
Models thermodynamics, reaction kinetics, and process physics
"""
import numpy as np
from typing import Dict, Tuple


class PhysicsEngine:
    """Simulates physical and chemical processes in the reactor"""

    # Physical constants
    R_GAS = 8.314  # J/mol-K

    def __init__(self, config: dict):
        """
        Initialize physics engine

        Args:
            config: Configuration dictionary with reactor constants and kinetics
        """
        # Reactor constants
        self.volume_total = config.get('volume_total', 10000)  # L
        self.heat_capacity = config.get('heat_capacity', 3.5)  # kJ/kg-K
        self.density_avg = config.get('density_avg', 0.95)  # kg/L
        self.heat_transfer_area = config.get('heat_transfer_area', 35)  # m2
        self.U_nominal = config.get('heat_transfer_coeff_nominal', 500)  # W/m2-K

        # Reaction kinetics
        self.delta_H_rxn = config.get('delta_H_rxn', -80)  # kJ/mol (exothermic)
        self.E_a = config.get('activation_energy', 85)  # kJ/mol
        self.k0 = config.get('k0', 1.5e10)  # Pre-exponential factor

        # Current heat transfer coefficient (can degrade with fouling)
        self.U_current = self.U_nominal

    def calculate_reaction_rate(self, temp: float, monomer_conc: float,
                                initiator_conc: float) -> float:
        """
        Calculate polymerization reaction rate using Arrhenius equation

        Args:
            temp: Temperature (degC)
            monomer_conc: Monomer concentration (mol/L)
            initiator_conc: Initiator concentration (mol/L)

        Returns:
            Reaction rate (mol/L-s)
        """
        T_kelvin = temp + 273.15

        # Arrhenius equation: k = k0 * exp(-Ea/RT)
        k = self.k0 * np.exp(-self.E_a / (self.R_GAS * T_kelvin / 1000))  # E_a in kJ/mol

        # Rate = k * [M] * [I]^0.5 (half-order in initiator)
        rate = k * monomer_conc * (initiator_conc ** 0.5)

        return rate

    def calculate_heat_generation(self, reaction_rate: float, volume: float) -> float:
        """
        Calculate heat generation from reaction

        Args:
            reaction_rate: Reaction rate (mol/L-s)
            volume: Reactor volume (L)

        Returns:
            Heat generation rate (kW)
        """
        # Q = rate * volume * deltaH_rxn
        Q_rxn = reaction_rate * volume * abs(self.delta_H_rxn) / 1000  # Convert to kW

        return Q_rxn

    def calculate_jacket_heat_removal(self, T_reactor: float, T_jacket_inlet: float,
                                     jacket_flow: float) -> Tuple[float, float]:
        """
        Calculate heat removal through jacket

        Args:
            T_reactor: Reactor temperature (degC)
            T_jacket_inlet: Jacket inlet temperature (degC)
            jacket_flow: Jacket flow rate (L/min)

        Returns:
            (heat_removed_kW, jacket_outlet_temp)
        """
        # Heat transfer: Q = U * A * LMTD
        # Simplified: Q = U * A * (T_reactor - T_jacket_avg)

        # Cp of cooling water
        Cp_water = 4.18  # kJ/kg-K
        rho_water = 1.0  # kg/L

        # Flow in kg/s
        mass_flow = jacket_flow * rho_water / 60  # kg/s

        # Assume jacket outlet approaches reactor temp based on residence time
        # Simple model: outlet = inlet + heat_transfer / (flow * Cp)

        if jacket_flow < 1.0:  # Minimal flow
            return 0.0, T_jacket_inlet

        # Average jacket temp (between inlet and outlet)
        # Use iterative approach for better accuracy
        T_jacket_avg = T_jacket_inlet
        for _ in range(3):  # Iterate 3 times for convergence
            # Heat transfer
            delta_T = T_reactor - T_jacket_avg
            Q_jacket = self.U_current * self.heat_transfer_area * delta_T / 1000  # kW

            # Jacket outlet temp
            if mass_flow > 0:
                T_jacket_outlet = T_jacket_inlet + Q_jacket / (mass_flow * Cp_water)
            else:
                T_jacket_outlet = T_jacket_inlet

            # Update average
            T_jacket_avg = (T_jacket_inlet + T_jacket_outlet) / 2

        # Final calculation
        delta_T = T_reactor - T_jacket_avg
        Q_jacket = max(0, self.U_current * self.heat_transfer_area * delta_T / 1000)  # kW

        if mass_flow > 0:
            T_jacket_outlet = T_jacket_inlet + Q_jacket / (mass_flow * Cp_water)
        else:
            T_jacket_outlet = T_jacket_inlet

        return Q_jacket, T_jacket_outlet

    def update_reactor_temperature(self, T_current: float, Q_rxn: float,
                                   Q_jacket: float, Q_steam: float,
                                   mass: float, dt: float) -> float:
        """
        Update reactor temperature based on energy balance

        Args:
            T_current: Current temperature (degC)
            Q_rxn: Heat generation from reaction (kW)
            Q_jacket: Heat removal through jacket (kW)
            Q_steam: Heat addition from steam (kW)
            mass: Reactor mass (kg)
            dt: Time step (s)

        Returns:
            New temperature (degC)
        """
        # Energy balance: m*Cp*dT/dt = Q_rxn + Q_steam - Q_jacket - Q_loss

        # Ambient heat loss (simplified)
        Q_loss = 0.5  # kW (constant small loss)

        # Net heat rate
        Q_net = Q_rxn + Q_steam - Q_jacket - Q_loss  # kW

        # Temperature change: dT = Q * dt / (m * Cp)
        dT = Q_net * dt / (mass * self.heat_capacity)

        T_new = T_current + dT

        return T_new

    def calculate_vapor_pressure(self, temp: float) -> float:
        """
        Calculate vapor pressure using Antoine equation

        Args:
            temp: Temperature (degC)

        Returns:
            Vapor pressure (bar)
        """
        # Simplified Antoine equation for typical organic solvents
        # P = 10^(A - B/(C + T))

        A = 7.0
        B = 1500
        C = 230

        log_P = A - B / (C + temp)
        P_vapor = 10 ** log_P / 750.06  # Convert mmHg to bar

        return P_vapor

    def calculate_reactor_pressure(self, temp: float, nitrogen_moles: float,
                                   vapor_volume: float) -> float:
        """
        Calculate total reactor pressure

        Args:
            temp: Temperature (degC)
            nitrogen_moles: Moles of nitrogen in vapor space
            vapor_volume: Vapor space volume (L)

        Returns:
            Total pressure (bar)
        """
        T_kelvin = temp + 273.15

        # Vapor pressure from solvent/monomer
        P_vapor = self.calculate_vapor_pressure(temp)

        # Nitrogen partial pressure (ideal gas law)
        if vapor_volume > 0:
            P_nitrogen = nitrogen_moles * self.R_GAS * T_kelvin / (vapor_volume * 0.001)
            P_nitrogen = P_nitrogen / 100000  # Pa -> bar
        else:
            P_nitrogen = 0

        P_total = P_vapor + P_nitrogen + 1.01325  # Add atmospheric baseline

        return P_total

    def calculate_viscosity(self, conversion: float, temp: float) -> float:
        """
        Calculate mixture viscosity based on conversion

        Args:
            conversion: Monomer conversion (0-1)
            temp: Temperature (degC)

        Returns:
            Viscosity (cP)
        """
        # Base viscosity (monomer/solvent)
        visc_base = 1.5  # cP

        # Polymer increases viscosity dramatically
        # eta = eta0 * (1 + k * conversion)^2.5
        k_visc = 15
        visc = visc_base * (1 + k_visc * conversion) ** 2.5

        # Temperature effect (decreases with temperature)
        temp_factor = np.exp((85 - temp) / 50)
        visc = visc * temp_factor

        return max(1.0, min(visc, 5000))  # Clamp to reasonable range

    def calculate_agitator_power(self, rpm: float, viscosity: float,
                                level: float) -> float:
        """
        Calculate agitator power consumption

        Args:
            rpm: Agitator speed (RPM)
            viscosity: Fluid viscosity (cP)
            level: Reactor level (%)

        Returns:
            Power (kW)
        """
        # Power number correlation: P = Np * rho * N^3 * D^5
        Np = 2.0  # Power number (dimensionless, depends on impeller)
        D = 1.5  # Impeller diameter (m)
        rho = self.density_avg * 1000  # kg/m3

        # Convert RPM to rev/s
        N = rpm / 60

        # Base power
        P_base = Np * rho * (N ** 3) * (D ** 5) / 1000  # kW

        # Viscosity correction (more viscous = more power)
        visc_factor = 1 + (viscosity / 100) * 0.5

        # Level correction (less liquid = less power)
        level_factor = (level / 100) ** 2

        P_total = P_base * visc_factor * level_factor

        return max(0.1, min(P_total, 100))  # Clamp to reasonable range

    def degrade_heat_transfer(self, fouling_factor: float):
        """
        Degrade heat transfer coefficient due to fouling

        Args:
            fouling_factor: Fouling factor (0 = no fouling, 1 = complete fouling)
        """
        self.U_current = self.U_nominal * (1 - fouling_factor * 0.6)  # Max 60% degradation


if __name__ == "__main__":
    # Test physics engine
    config = {
        'volume_total': 10000,
        'heat_capacity': 3.5,
        'density_avg': 0.95,
        'heat_transfer_area': 35,
        'heat_transfer_coeff_nominal': 500,
        'delta_H_rxn': -80,
        'activation_energy': 85,
        'k0': 1.5e10
    }

    engine = PhysicsEngine(config)

    # Test reaction rate at 85 degC
    rate = engine.calculate_reaction_rate(85, monomer_conc=3.0, initiator_conc=0.05)
    print(f"Reaction rate at 85°C: {rate:.6f} mol/L-s")

    # Test heat generation
    Q_rxn = engine.calculate_heat_generation(rate, 7000)
    print(f"Heat generation: {Q_rxn:.2f} kW")

    # Test jacket heat removal
    Q_jacket, T_outlet = engine.calculate_jacket_heat_removal(85, 15, 100)
    print(f"Jacket heat removal: {Q_jacket:.2f} kW, Outlet: {T_outlet:.1f}°C")

    # Test temperature update
    mass = 7000 * 0.95  # kg
    T_new = engine.update_reactor_temperature(85, Q_rxn, Q_jacket, 0, mass, 1.0)
    print(f"New temperature after 1s: {T_new:.2f}°C")

    # Test pressure
    P = engine.calculate_reactor_pressure(85, nitrogen_moles=50, vapor_volume=3000)
    print(f"Reactor pressure: {P:.2f} bar")

    # Test viscosity
    visc = engine.calculate_viscosity(0.8, 85)
    print(f"Viscosity at 80% conversion: {visc:.1f} cP")

    # Test agitator power
    power = engine.calculate_agitator_power(180, visc, 70)
    print(f"Agitator power: {power:.1f} kW")
