#!/usr/bin/env python3
"""Exercise display aliases without loading LVGL."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'app'))
from material_names import file_material, material_name, slot_material_labels


class MaterialNamesTest(unittest.TestCase):
    def test_material_families_and_grades(self):
        for name, alias in (
            ('Carbon Fiber Reinforced Nylon PA12', 'PA12-CF'),
            ('Polycarbonate High Temperature PC Blend', 'PC Blend'),
            ('PETG High Flow Matte', 'PETG HF'),
            ('Thermoplastic Polyurethane 95A', 'TPU 95A'),
            ('PA6 GF25', 'PA6-GF25'),
            ('PLA Plus', 'PLA+'),
        ):
            with self.subTest(name=name):
                self.assertEqual(material_name(name), alias)
                self.assertEqual(material_name(alias), alias)

    def test_mixed_case_and_vendor_prefixes(self):
        for name, alias in (
            ('  pEtG   hIgH fLoW  ', 'PETG HF'),
            ('Bambu Lab: TPU-95a', 'TPU 95A'),
            ('pOlYmAkEr PC Blend', 'PC Blend'),
            ('Anycubic_PA12 CF', 'PA12-CF'),
        ):
            with self.subTest(name=name):
                self.assertEqual(material_name(name), alias)

    def test_unknown_and_empty_names_are_preserved(self):
        for name in (None, '', '  ', '?', ' Experimental Fiber X-19+ ', 'eSUN PETG Custom',
                     'PolymakerX PC Blend', 'PLA Prototype', 'Carbon Fiber Reinforced Nylon PA11'):
            with self.subTest(name=name):
                self.assertEqual(material_name(name), name)

    def test_slot_labels_keep_colliding_raw_identifiers(self):
        for requested, loaded in (
            ('PETG High Flow Matte', 'PETG HF'),
            ('Bambu PLA', 'PLA'),
            ('PLA Silk', 'Silk PLA'),
            ('Nylon', 'PA'),
            ('Polycarbonate High Temperature PC Blend', 'PC Blend'),
        ):
            with self.subTest(requested=requested, loaded=loaded):
                self.assertEqual(material_name(requested), material_name(loaded))
                for want, have in ((requested, loaded), (loaded, requested)):
                    gates = [{'ok': True, 'mat': have}]
                    self.assertEqual(slot_material_labels([want], gates), {want: want, have: have})

    def test_slot_labels_allow_unambiguous_aliases(self):
        want = 'PETG High Flow Matte'
        gates = [{'ok': True, 'mat': want}, {'ok': False, 'mat': 'PETG HF'}]
        self.assertEqual(slot_material_labels([want], gates), {want: 'PETG HF'})

    def test_file_summary_keeps_the_first_grade_when_space_is_limited(self):
        names = ('Carbon Fiber Reinforced Nylon PA12', 'PA12-CF', 'Polycarbonate Blend', 'PLA+')
        metadata = {'tools': [{'type': name} for name in names]}
        self.assertEqual(file_material('', metadata), '+'.join(names))
        self.assertEqual(file_material('', metadata, fits=lambda _: True), 'PA12-CF+PC Blend+PLA+')
        self.assertEqual(file_material('', metadata, fits=lambda _: False), 'PA12-CF +2')


if __name__ == '__main__':
    unittest.main()
