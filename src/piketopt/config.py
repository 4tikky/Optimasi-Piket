"""Konfigurasi eksperimen dan penanganan status kelayakan."""

from dataclasses import dataclass
from math import isfinite


class InfeasibleProblem(ValueError):
    """Matching membuktikan bahwa kebutuhan tidak dapat dipenuhi."""


class SearchFailure(RuntimeError):
    """Pencarian tidak menghasilkan solusi layak meski input diperkirakan layak."""


@dataclass(frozen=True)
class GAConfig:
    population_size: int = 50
    generations: int = 100
    crossover_rate: float = 0.8
    mutation_rate: float = 0.2
    tournament_size: int = 3
    elite_size: int = 2
    random_seed: int = 42
    early_stopping: int | None = None

    def __post_init__(self):
        counts = {
            "population_size": (self.population_size, 1),
            "generations": (self.generations, 0),
            "tournament_size": (self.tournament_size, 1),
            "elite_size": (self.elite_size, 0),
            "random_seed": (self.random_seed, 0),
        }
        if any(type(value) is not int or value < lower for value, lower in counts.values()):
            raise ValueError("Ukuran, generasi, elit, dan seed GA harus integer pada rentang yang valid.")
        if self.tournament_size > self.population_size or self.elite_size >= self.population_size:
            raise ValueError("Turnamen tidak boleh melebihi populasi dan elit harus lebih sedikit dari populasi.")
        if any(not 0 <= rate <= 1 for rate in (self.crossover_rate, self.mutation_rate)):
            raise ValueError("Probabilitas operator harus berada pada rentang 0–1.")
        if self.early_stopping is not None and (type(self.early_stopping) is not int or self.early_stopping < 1):
            raise ValueError("early_stopping harus None atau jumlah generasi positif.")


def objective_weights(weights, names, active, normalize=False):
    if set(weights) != set(names) or any(not isfinite(value) or value < 0 for value in weights.values()):
        raise ValueError("Bobot objektif harus sesuai komponen dan bernilai nonnegatif hingga.")
    selected = {key: float(weights[key]) if key in active else 0.0 for key in names}
    total = sum(selected.values())
    if not total:
        raise ValueError("Sedikitnya satu komponen aktif harus memiliki bobot positif.")
    return {key: value / total for key, value in selected.items()} if normalize else selected
