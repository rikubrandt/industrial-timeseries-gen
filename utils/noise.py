"""
Noise Generation Utilities
Provides realistic sensor noise models
"""
import numpy as np
from scipy import signal


class NoiseGenerator:
    """Generate realistic sensor noise patterns"""

    @staticmethod
    def white_noise(std: float, size: int = 1) -> np.ndarray:
        """
        Generate white (Gaussian) noise

        Args:
            std: Standard deviation
            size: Number of samples

        Returns:
            Array of noise values
        """
        return np.random.normal(0, std, size)

    @staticmethod
    def pink_noise(std: float, size: int, alpha: float = 1.0) -> np.ndarray:
        """
        Generate pink (1/f) noise using Voss-McCartney algorithm

        Args:
            std: Target standard deviation
            size: Number of samples
            alpha: Spectral slope (1.0 for pink, 2.0 for brown)

        Returns:
            Array of pink noise values
        """
        # Generate white noise
        white = np.random.randn(size)

        # Apply 1/f filter in frequency domain
        fft_white = np.fft.rfft(white)
        freqs = np.fft.rfftfreq(size)

        # Avoid division by zero
        freqs[0] = 1e-10

        # Apply 1/f^alpha scaling
        fft_pink = fft_white / (freqs ** (alpha / 2))

        # Convert back to time domain
        pink = np.fft.irfft(fft_pink, n=size)

        # Normalize to target std
        pink = pink / np.std(pink) * std

        return pink

    @staticmethod
    def correlated_noise(std: float, size: int, correlation_time: float,
                        dt: float = 1.0) -> np.ndarray:
        """
        Generate temporally correlated noise using AR(1) process

        Args:
            std: Standard deviation
            size: Number of samples
            correlation_time: Correlation time constant (seconds)
            dt: Time step (seconds)

        Returns:
            Array of correlated noise values
        """
        # AR(1) coefficient
        rho = np.exp(-dt / correlation_time)

        # Generate white noise
        white_std = std * np.sqrt(1 - rho**2)
        white = np.random.normal(0, white_std, size)

        # Apply AR(1) recursion
        corr = np.zeros(size)
        corr[0] = white[0]

        for i in range(1, size):
            corr[i] = rho * corr[i-1] + white[i]

        return corr

    @staticmethod
    def cyclic_noise(amplitude: float, period: float, size: int,
                    dt: float = 1.0, phase: float = 0.0) -> np.ndarray:
        """
        Generate cyclic (sinusoidal) noise component

        Args:
            amplitude: Amplitude of oscillation
            period: Period in seconds
            size: Number of samples
            dt: Time step (seconds)
            phase: Phase offset (radians)

        Returns:
            Array of cyclic values
        """
        t = np.arange(size) * dt
        omega = 2 * np.pi / period
        return amplitude * np.sin(omega * t + phase)


class FirstOrderFilter:
    """First-order lag filter (exponential smoothing)"""

    def __init__(self, time_constant: float, dt: float = 1.0):
        """
        Initialize filter

        Args:
            time_constant: Filter time constant (seconds)
            dt: Time step (seconds)
        """
        self.tau = time_constant
        self.dt = dt
        self.alpha = 1 - np.exp(-dt / time_constant) if time_constant > 0 else 1.0
        self.last_output = 0.0

    def filter(self, input_value: float) -> float:
        """
        Apply filter to input value

        Args:
            input_value: Current input

        Returns:
            Filtered output
        """
        self.last_output = self.last_output + self.alpha * (input_value - self.last_output)
        return self.last_output

    def reset(self, value: float = 0.0):
        """Reset filter state"""
        self.last_output = value


class DeadZone:
    """Dead zone / hysteresis model"""

    def __init__(self, threshold: float):
        """
        Initialize dead zone

        Args:
            threshold: Dead zone half-width
        """
        self.threshold = threshold
        self.last_output = 0.0

    def apply(self, input_value: float) -> float:
        """
        Apply dead zone to input

        Args:
            input_value: Current input

        Returns:
            Output with dead zone applied
        """
        delta = input_value - self.last_output

        if abs(delta) > self.threshold:
            self.last_output = input_value

        return self.last_output


class Saturator:
    """Value saturation / clamping"""

    def __init__(self, min_val: float, max_val: float):
        """
        Initialize saturator

        Args:
            min_val: Minimum value
            max_val: Maximum value
        """
        self.min_val = min_val
        self.max_val = max_val

    def apply(self, value: float) -> float:
        """Apply saturation limits"""
        return np.clip(value, self.min_val, self.max_val)


if __name__ == "__main__":
    # Test noise generators
    import matplotlib.pyplot as plt

    size = 1000
    dt = 1.0

    # Generate different noise types
    white = NoiseGenerator.white_noise(1.0, size)
    pink = NoiseGenerator.pink_noise(1.0, size)
    corr = NoiseGenerator.correlated_noise(1.0, size, correlation_time=10.0, dt=dt)
    cyclic = NoiseGenerator.cyclic_noise(2.0, period=100.0, size=size, dt=dt)

    # Test filter
    filt = FirstOrderFilter(time_constant=5.0, dt=dt)
    step_input = np.concatenate([np.zeros(100), np.ones(900)])
    filtered = np.array([filt.filter(x) for x in step_input])

    print("Noise generation test completed")
    print(f"White noise std: {np.std(white):.3f}")
    print(f"Pink noise std: {np.std(pink):.3f}")
    print(f"Correlated noise std: {np.std(corr):.3f}")
