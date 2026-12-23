"""Publication metadata, evidence binding and artifact checks."""
from __future__ import annotations

import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PublicationTests(unittest.TestCase):
    def test_metadata_and_no_doi_claim(self):
        pub = json.loads((ROOT / "publication.json").read_text(encoding="utf-8"))
        self.assertEqual(pub["release_status"], "unreleased")
        self.assertNotIn("doi", pub)
        self.assertEqual((ROOT / "README.md").read_text(encoding="utf-8").splitlines()[0], "# " + pub["title"])
        self.assertIn(pub["title"], (ROOT / "CITATION.cff").read_text(encoding="utf-8"))
        self.assertIn(pub["version"], (ROOT / "CITATION.cff").read_text(encoding="utf-8"))
        cfg_text = (ROOT / "docs/manuscript/config.yaml").read_text(encoding="utf-8")
        self.assertIn("title: " + pub["title"], cfg_text)
        self.assertIn("alt: " + pub["alt"], cfg_text)
        self.assertIn("release_status: unreleased", cfg_text)
        self.assertNotIn("doi:", cfg_text)

    def test_component_bindings(self):
        pub = json.loads((ROOT / "publication.json").read_text(encoding="utf-8"))
        self.assertTrue(pub["components"])
        for rel, expected in pub["components"].items():
            self.assertEqual(sha(ROOT / rel), expected, rel)

    def test_evidence_register_and_measurements(self):
        meas = json.loads((ROOT / "data/measurements.json").read_text(encoding="utf-8"))
        self.assertEqual(meas["evidence_manifest_sha256"], sha(ROOT / "evidence/manifest.json"))
        for name, expected in meas["evidence_files_sha256"].items():
            self.assertEqual(sha(ROOT / "evidence" / name), expected, name)
        self.assertIn("analysis", " ".join(meas["evidence"]))

    def test_figure_registry(self):
        reg = json.loads((ROOT / "docs/manuscript/figures/figure_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(reg["schema_version"], "template-infrastructure-figure-registry-v1")
        labels = [item["label"] for item in reg["figures"]]
        self.assertEqual(len(labels), 4)
        self.assertEqual(len(set(labels)), 4)
        text = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "docs/manuscript").glob("0*.md")))
        for item in reg["figures"]:
            self.assertTrue((ROOT / "docs/manuscript/figures" / item["filename"]).is_file())
            self.assertTrue(item["metadata"]["alt_text"].strip())
            self.assertEqual(item["generated_by"], "scripts/illustrate.py")
            short = item["label"].split(":", 1)[1]
            self.assertIn("[@fig:" + short + "]", text)
        self.assertTrue((ROOT / "docs/manuscript/figures/cover.png").is_file())

    def test_offline_receipt_matches_pdf(self):
        receipt = json.loads((ROOT / "paper/receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["release_status"], "unreleased")
        self.assertEqual(receipt["manuscript_doi"], "")
        self.assertGreater(receipt["pages"], 0)
        self.assertEqual(receipt["figures"], 5)
        pdf = ROOT / "paper" / (ROOT.name + ".pdf")
        pages = len(re.findall(rb"/Type\s*/Page\b", pdf.read_bytes()))
        self.assertEqual(receipt["pages"], pages)
        self.assertTrue((ROOT / "paper" / (ROOT.name + ".html")).is_file())
        self.assertEqual(len(receipt["pdf_sha256"]), 64)
        self.assertEqual(len(receipt["offline_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
