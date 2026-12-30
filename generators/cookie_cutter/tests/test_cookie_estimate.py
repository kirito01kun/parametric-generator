import json
from pathlib import Path

import numpy as np

from generators.cookie_cutter.generator import GENERATOR, CookieCutterParams
from parametric_generator.estimate import estimate
from parametric_generator.printers import Printer, active_printer

REFERENCE = json.loads((Path(__file__).parent / "data" / "a1mini_cutter_slicer_reference.json").read_text())["samples"]


def _errors(printer, generator_id, every=3):
    time, weight = [], []
    for sample in REFERENCE[::every]:
        mesh = GENERATOR.build(CookieCutterParams(shape=sample["shape"], size_mm=sample["size_mm"]))
        est = estimate(mesh, printer, generator_id)
        time.append(abs(est["time_min"] * 60 - sample["time_s"]) / sample["time_s"])
        weight.append(abs(est["weight_g"] - sample["weight_g"]) / sample["weight_g"])
    return np.array(time), np.array(weight)


def test_the_printers_own_cutter_settings_keep_the_estimate_close_to_real_slices():
    printer = active_printer()
    assert printer.id == "bambu-a1-mini" and "cookie_cutter" in printer.generator_settings
    time, weight = _errors(printer, "cookie_cutter")
    # fitted on 90 slices: time median 2 %, all within 11 %; on 53 shapes never used in the fit: median 2.1 %, all within 8 %. Weight runs about 4 % light.
    assert np.median(time) < 0.06 and time.max() < 0.20
    assert np.median(weight) < 0.06 and weight.max() < 0.10


def test_the_general_settings_would_be_far_off_for_cutters_which_is_why_they_have_their_own():
    printer = Printer.model_validate({**active_printer().model_dump(), "generator_settings": {}})
    time, _ = _errors(printer, "cookie_cutter", every=4)
    assert np.median(time) > 0.20 and time.max() > 0.5  # the vase-and-solid settings over-estimate a thin ring by a quarter, and a curly one by far more


def test_the_cutter_estimate_says_which_settings_it_used():
    mesh = GENERATOR.build(CookieCutterParams())
    assert estimate(mesh, active_printer(), "cookie_cutter")["assumptions"]["calibrated_for"] == "cookie_cutter"
    assert estimate(mesh, active_printer())["assumptions"]["calibrated_for"] is None
