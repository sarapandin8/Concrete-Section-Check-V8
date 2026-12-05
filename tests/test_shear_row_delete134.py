"""Focused tests of explicit provided stirrup row deletion."""
import unittest
import pandas as pd
from concrete_pmm_pro.ui.shear_row_delete134 import (
    TABLE, TORSION, REVISION, VALID, TORSION_EDITOR, row_label, split_delete, publish_deletion,
)

def table():
    return pd.DataFrame([
        {"Active":True,"Zone":"Left","x_start_m":0.,"x_end_m":1.5,"Bar Size":"DB12","Diameter_mm":12.,"Spacing_mm":70.},
        {"Active":True,"Zone":"Middle","x_start_m":1.5,"x_end_m":23.5,"Bar Size":"DB16","Diameter_mm":17.,"Spacing_mm":100.},
        {"Active":True,"Zone":"Right","x_start_m":23.5,"x_end_m":25.,"Bar Size":"DB12","Diameter_mm":12.,"Spacing_mm":70.},
        {"Active":False,"Zone":None,"x_start_m":None,"x_end_m":None,"Bar Size":None,"Diameter_mm":12.,"Spacing_mm":150.},
    ])

class ShearDeleteTests(unittest.TestCase):
    def test_blank_extra_row_preserves_valid_zones_and_source(self):
        base=table()
        self.assertIn("Row 4 · (blank zone)",row_label(base,3))
        remaining,removed=split_delete(base,[3])
        pd.testing.assert_frame_equal(remaining,base.iloc[:3].reset_index(drop=True))
        self.assertEqual(len(base),4)
        self.assertEqual(removed,{"Zone"})

    def test_remove_middle_keeps_diameter_override_of_survivor(self):
        base=table()
        remaining,removed=split_delete(base,["0","3"])
        self.assertEqual(remaining["Diameter_mm"].tolist(),[17.,12.])
        self.assertEqual(remaining["Zone"].tolist(),["Middle","Right"])
        self.assertEqual(removed,{"Left","Zone"})

    def test_live_and_persistent_data_follow_same_operation(self):
        base=table()
        records=[{"Zone":name,"Closed Loop":True} for name in ["Left","Middle","Right","Zone"]]
        state={TABLE:base,TORSION:records,REVISION:7,VALID:True,
               TORSION_EDITOR:{"edited_rows":{0:{"Closed Loop":True}}},
               "project_metadata":{TABLE:base.to_dict("records"),TORSION:records,"other":"retained"}}
        remaining,removed=split_delete(base,[1,3])
        self.assertTrue(publish_deletion(state,remaining,removed))
        self.assertEqual(state[REVISION],8)
        self.assertFalse(state[VALID])
        self.assertNotIn(TORSION_EDITOR,state)
        self.assertEqual(state[TORSION],[records[0],records[2]])
        self.assertEqual(state["project_metadata"][TORSION],state[TORSION])
        self.assertEqual(state["project_metadata"][TABLE],remaining.to_dict("records"))
        self.assertEqual(state["project_metadata"]["other"],"retained")
        self.assertEqual(len(state[TABLE]),2)

    def test_delete_all_is_persisted_empty_not_template(self):
        base=table();state={TABLE:base,"project_metadata":{TORSION:[{"Zone":"Left","Closed Loop":True}]}}
        remaining,removed=split_delete(base,range(len(base)))
        publish_deletion(state,remaining,removed)
        self.assertTrue(state[TABLE].empty)
        self.assertEqual(list(state[TABLE].columns),list(base.columns))
        self.assertEqual(state["project_metadata"][TABLE],[])
        self.assertEqual(state[TORSION],[])

    def test_invalid_selection_never_deletes_or_mutates(self):
        base=table();state={TABLE:base,REVISION:1}
        remaining,removed=split_delete(base,[True,-1,99,1.5,"bad"])
        pd.testing.assert_frame_equal(remaining,base)
        self.assertFalse(publish_deletion(state,remaining,removed))
        self.assertEqual(state[REVISION],1)

    def test_duplicate_zone_does_not_inherit_deleted_qualification(self):
        base=table();base.loc[1,"Zone"]="Left"
        state={TABLE:base,TORSION:[{"Zone":"Left","Closed Loop":True},{"Zone":"Right","Closed Loop":True}]}
        remaining,removed=split_delete(base,[0])
        publish_deletion(state,remaining,removed)
        self.assertIn("Left",state[TABLE]["Zone"].tolist())
        self.assertEqual(state[TORSION],[{"Zone":"Right","Closed Loop":True}])
