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
    def test_metadata_and_release_doi(self):
        pub = json.loads((ROOT / "publication.json").read_text(encoding="utf-8"))
        self.assertEqual(pub["release_status"], "published")
        self.assertEqual(pub["version"], "2026.12.23")
        self.assertRegex(pub["doi"], r"^10\.5281/zenodo\.\d+$")
        self.assertRegex(pub["concept_doi"], r"^10\.5281/zenodo\.\d+$")
        self.assertNotEqual(pub["doi"], pub["concept_doi"])
        self.assertEqual(pub["conceptrecid"], str(pub["concept_doi"]).split(".")[-1])
        self.assertEqual(pub["zenodo_record_id"], str(pub["doi"]).split(".")[-1])
        self.assertEqual(pub["release_tag"], "v2026.12.23.1")
        self.assertEqual(pub["publication_date"], "2026-12-23")
        self.assertEqual(
            pub["github_release"],
            f"https://github.com/ActiveInferenceInstitute/{ROOT.name}/releases/tag/v2026.12.23.1",
        )
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(readme.splitlines()[0], "# " + pub["title"])
        self.assertIn(pub["doi"], readme)
        self.assertIn(pub["concept_doi"], readme)
        self.assertNotIn("no DOI assigned", readme)
        cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        for key in ("title", "version", "doi"):
            self.assertIn(pub[key], cff)
        self.assertIn(pub["concept_doi"], cff)
        self.assertNotIn("no DOI assigned", cff)
        cfg_text = (ROOT / "docs/manuscript/config.yaml").read_text(encoding="utf-8")
        self.assertIn(pub["title"], cfg_text)
        self.assertIn(pub["alt"], cfg_text)
        self.assertIn("release_status: published", cfg_text)
        self.assertIn("doi: " + pub["doi"], cfg_text)
        self.assertNotIn("release_status: unreleased", cfg_text)
        repro = (ROOT / "docs/manuscript/05_reproducibility.md").read_text(encoding="utf-8")
        self.assertIn(pub["doi"], repro)
        self.assertNotIn("unreleased research preprint", repro)
        self.assertTrue((ROOT / "docs/release.md").is_file())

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
        pub = json.loads((ROOT / "publication.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["release_status"], "published")
        self.assertEqual(receipt["manuscript_doi"], pub["doi"])
        self.assertEqual(receipt["doi_status"], pub["doi"])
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
