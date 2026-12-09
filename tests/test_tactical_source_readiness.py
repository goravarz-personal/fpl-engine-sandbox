import json
from pathlib import Path
from unittest import TestCase

from research.tools.tactical_source_readiness import run


class TacticalSourceReadinessTests(TestCase):
    def test_archived_sources_cannot_be_moved_to_earlier_origins(self):
        result = run()
        artifact = Path("experiments/diagnostics/dec09-tactical-source-readiness.json")
        self.assertEqual(json.loads(json.dumps(result)), json.loads(artifact.read_bytes()))
        self.assertEqual(result["by_origin"][14]["paired_possession"], 0)
        self.assertEqual(result["by_origin"][15]["paired_possession"], 120)
