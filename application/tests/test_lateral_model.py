import sys
import unittest
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1] / "service"
sys.path.insert(0, str(SERVICE_DIR))

from lateral_model import predict_lateral_behavior, encode_normalized_sliders

class LateralModelTests(unittest.TestCase):
    def test_three_bands_and_rwd_baseline(self):
        result = predict_lateral_behavior({"frontSprings":0,"frontShocks":0,"frontSwayBar":0,
            "rearSprings":0,"rearShocks":0,"rearSwayBar":0},{"mass":1560,"drivetrain":"RWD"})
        self.assertEqual([x["speed_kmh"] for x in result["bands"]],[60,120,200])
        self.assertEqual(result["vehicle_adaptation"]["drivetrain"],"RWD")
        self.assertAlmostEqual(result["bands"][0]["pred_slip_model_units"],
            0.02652-0.00013*60+0.05078+0.15165*0.39,places=6)

    def test_fwd_and_awd_profiles_differ(self):
        sliders={"frontSprings":.2,"frontShocks":.1,"frontSwayBar":.3,
                 "rearSprings":-.2,"rearShocks":-.1,"rearSwayBar":-.3}
        fwd=predict_lateral_behavior(sliders,{"mass":1400,"drivetrain":"FWD"})
        awd=predict_lateral_behavior(sliders,{"mass":1400,"drivetrain":"AWD"})
        self.assertNotEqual(fwd["bands"][1]["pred_slip_model_units"],awd["bands"][1]["pred_slip_model_units"])

    def test_mass_coeff_baseline_and_experimental_are_auditable(self):
        args=({"frontSprings":0,"rearSprings":0},{"mass":1700,"drivetrain":"RWD"})
        base=predict_lateral_behavior(*args,mass_coeff=0)
        exp=predict_lateral_behavior(*args,mass_coeff=.08)
        self.assertNotEqual(base["bands"][1]["pred_slip_model_units"],exp["bands"][1]["pred_slip_model_units"])
        self.assertEqual(base["vehicle_adaptation"]["mass_coeff"],0)

    def test_bop_multiplier(self):
        result=predict_lateral_behavior({},{"mass":1500,"drivetrain":"AWD"},{"bop":{"mass":1.1}})
        self.assertAlmostEqual(result["vehicle_adaptation"]["mass_kg"],1650)

    def test_normalized_slider_byte_encoding(self):\n        rows=encode_normalized_sliders({"frontSprings":-0.79,"rearSprings":-0.765,"frontLowering":1.2})\n        front=next(x for x in rows if x["key"]=="frontSprings")\n        rear=next(x for x in rows if x["key"]=="rearSprings")\n        height=next(x for x in rows if x["key"]=="frontLowering")\n        self.assertEqual(front["setup_byte"],21)\n        self.assertAlmostEqual(front["encoded_normalized"],-0.79)\n        self.assertEqual(rear["setup_byte"],24)\n        self.assertEqual(height["setup_byte"],200)\n        self.assertEqual(front["part_range_status"],"unknown_without_GLOBALB_BUN")\n\n    def test_drivetrain_priority(self):
        explicit=predict_lateral_behavior({},{"drivetrain":"FWD","rearShare":.9},{"driveSplit":.9})
        rear_share=predict_lateral_behavior({},{"rearShare":.1},{"driveSplit":.9})
        live_split=predict_lateral_behavior({}, {}, {"driveSplit":.1})
        self.assertEqual(explicit["vehicle_adaptation"]["drivetrain"],"FWD")
        self.assertEqual(rear_share["vehicle_adaptation"]["drivetrain"],"FWD")
        self.assertEqual(live_split["vehicle_adaptation"]["drivetrain"],"FWD")

if __name__ == "__main__": unittest.main()
