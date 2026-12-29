"""One call that runs every check and gathers the numbers a person wants to see next to them.

    report = check(mesh, params)
    report.ok            # False when an error blocks export
    report.issues        # errors and warnings (see validate.py)
    report.measurements  # size, volume, triangles, bed contact, thinnest wall, overhang
    report.advice        # hints, never errors: supports, a better orientation, vase (spiral) mode
    report.estimate      # rough print time, filament, weight and cost for the active printer (or None)

Used by the CLI, the API (checks panel and export gate) and the collage image.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import trimesh

from .advice import advise
from .build_volume import safe_size, volume_name_of
from .estimate import estimate
from .printers import active_printer
from .validate import (
    DEFAULT_BUILD_VOLUME_MM,
    DEFAULT_OVERHANG_LIMIT_DEG,
    DEFAULT_WALL_SAMPLES,
    CHECK_OPTION_NAMES,
    Issue,
    bed_contact_area,
    measure_wall_thickness,
    overhang_stats,
    validate,
)


@dataclass
class Report:
    issues: list[Issue]
    measurements: dict[str, Any]
    advice: list[dict[str, Any]] = field(default_factory=list)  # print-fit hints (advice.py): supports, orientation, vase mode
    check_options: dict[str, Any] = field(default_factory=dict)  # limits this generator changed from the defaults (contract.py)
    estimate: dict[str, Any] | None = None  # rough time, filament and cost (estimate.py); None for a mesh that is not solid

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        """'Passed', '1 warning', '2 errors, 1 warning'."""
        parts = []
        for count, word in ((len(self.errors), "error"), (len(self.warnings), "warning")):
            if count:
                parts.append(f"{count} {word}{'s' if count != 1 else ''}")
        return ", ".join(parts) or "Passed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "summary": self.summary(),
            "issues": [asdict(i) for i in self.issues],
            "measurements": self.measurements,
            "estimate": self.estimate,
            "advice": self.advice,
            "check_options": self.check_options,
        }


def check(
    mesh: trimesh.Trimesh,
    params: Any = None,
    *,
    wall_samples: int = DEFAULT_WALL_SAMPLES,
    with_advice: bool = True,
    options: dict[str, Any] | None = None,
    skip_advice: tuple[str, ...] = (),
    generator_id: str | None = None,
) -> Report:
    """Validate `mesh` against the print box chosen in `params` (the default box if None).

    `options` are the generator's own check settings (`Generator.check_options(params)`): the same keyword arguments as
    `validate()`. They are returned in the report so the person can see which limits are not the defaults.
    """
    options = dict(options or {})
    unknown = set(options) - CHECK_OPTION_NAMES
    if unknown:
        raise ValueError(f"Unknown check option(s): {', '.join(sorted(unknown))}")
    box = safe_size(volume_name_of(params)) if params is not None else DEFAULT_BUILD_VOLUME_MM
    solid = bool(mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0)

    thickness = measure_wall_thickness(mesh, wall_samples) if solid else None
    issues = validate(mesh, build_volume=box, wall_samples=wall_samples, thickness=thickness, **options)

    size = mesh.bounds[1] - mesh.bounds[0]
    limit = options.get("overhang_limit_deg", DEFAULT_OVERHANG_LIMIT_DEG)
    over_area, over_worst = overhang_stats(mesh, limit if limit is not None else DEFAULT_OVERHANG_LIMIT_DEG) if solid else (None, None)
    measurements: dict[str, Any] = {
        "size_mm": [round(float(v), 2) for v in size],
        "volume_cm3": round(float(mesh.volume) / 1000.0, 2) if solid else None,
        "triangles": int(len(mesh.faces)),
        "bed_contact_mm2": round(bed_contact_area(mesh), 1) if solid else None,
        # the 1st percentile, like the wall check itself: a lone reading at a rim is not a thin wall
        "min_wall_mm": round(float(np.percentile(thickness, 1)), 2) if thickness is not None and thickness.size else None,
        "overhang_area_mm2": round(over_area, 1) if over_area is not None else None,
        "overhang_worst_deg": round(over_worst, 1) if over_worst is not None else None,
        "safe_size_mm": [float(v) for v in box],
    }
    printer = active_printer()
    return Report(
        issues=issues,
        measurements=measurements,
        estimate=estimate(mesh, printer, generator_id) if solid else None,
        advice=[a for a in advise(mesh, printer) if a["code"] not in skip_advice] if solid and with_advice else [],
        check_options=options,
    )
