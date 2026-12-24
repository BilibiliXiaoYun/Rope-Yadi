"""Model-free regression tests for automatic live routing."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import numpy as np
import torch

from rope.yadi.all_faces import AllFaces, live_source


def landmarks(x):
    return np.array([(x - 10, 78), (x + 10, 78), (x, 91), (x - 7, 103), (x + 7, 103)], np.float32)


class AllFacesTests(TestCase):
    def setUp(self):
        self.auto = AllFaces(np.ones(512), ["sample"])
        self.vm = SimpleNamespace(yadi_auto=self.auto)
        self.ctrl = dict(SwapFacesButton=True, PreviewModeTextSel="Capture", MaskViewButton=False)

    def test_scope(self):
        self.assertIs(live_source(self.vm, self.ctrl), self.auto)
        self.assertIsNone(live_source(self.vm, dict(self.ctrl, PreviewModeTextSel="Video")))
        self.assertIsNone(live_source(self.vm, dict(self.ctrl, SwapFacesButton=False)))
        self.assertEqual(AllFaces().assign([landmarks(150)], 0), [])
        with self.assertRaises(ValueError):
            AllFaces(np.full(512, np.nan))

    @patch("rope.yadi.all_faces.time.monotonic", return_value=1.)
    def test_independent_caches_on_reorder_arrival_and_disappearance(self, clock):
        first = self.auto.assign([landmarks(70), landmarks(210)], 4)
        first[0][1]["_yadi_light"] = 10
        first[1][1]["_yadi_light"] = 80
        mixed = self.auto.assign([landmarks(212), np.zeros((5, 2)), landmarks(72),
                                  np.full((5, 2), np.nan), landmarks(300)], 4)
        self.assertEqual([state.get("_yadi_light") for _, state in mixed], [80, 10, None])
        self.assertEqual(self.auto.count, 3)
        self.assertTrue(all(s["AssignedEmbedding"] is self.auto.source for _, s in mixed))
        self.assertEqual(self.auto.assign([], 4), [])
        fresh = self.auto.assign([landmarks(70)], 4)[0][1]
        self.assertNotIn("_yadi_light", fresh)
        self.assertIsNot(fresh, self.auto.assign([landmarks(70)], 5)[0][1])
        clock.return_value = 2.
        self.assertNotIn("_yadi_light", self.auto.assign([landmarks(70)], 5)[0][1])

    def test_routing_without_models(self):
        # Synthetic landmarks and a no-op renderer exercise the real loop.
        from rope.VideoManager import VideoManager
        from rope.qt.window_capture import WindowCapture
        self.vm.control = self.ctrl
        self.vm.parameters = dict(DetectTypeTextSel="Retinaface", DetectScoreSlider=50,
                                  OrientSwitch=False, ThresholdSlider=60)
        self.vm.markers, self.vm.found_faces, self.vm.perf_test = [], [], False
        faces = [landmarks(20 + i*40) for i in range(12)]
        self.vm.models = SimpleNamespace(run_detect=Mock(return_value=faces),
                                         run_recognize=Mock(return_value=(1, None)))
        self.vm.swap_core = Mock(side_effect=lambda image, *a, **k: image)
        self.vm._warn_face_once = Mock()
        self.vm.findCosineDistance = Mock(return_value=90)
        cap = WindowCapture(None, self.vm, lambda: {})
        self.assertTrue(cap._needs_swap())
        image = torch.empty((512, 512, 3), dtype=torch.uint8)
        def run():
            with patch.object(torch.Tensor, "to", lambda tensor, *a, **k: tensor):
                return VideoManager._swap_video_inner(self.vm, image, 0, False)
        self.assertEqual(run().shape, image.shape)
        self.vm.models.run_recognize.assert_not_called()
        self.assertEqual(self.vm.swap_core.call_count, 12)
        self.assertEqual(self.vm.models.run_detect.call_args.kwargs["max_num"], 0)
        self.vm.swap_core.reset_mock()
        self.vm.models.run_detect.return_value = []
        run()
        self.vm.swap_core.assert_not_called()
        self.vm.found_faces = [dict(Embedding=1, AssignedEmbedding=2, SourceFaceAssignments=["manual"])]
        self.vm.yadi_auto = AllFaces()
        self.assertFalse(cap._needs_swap())
        self.vm.yadi_auto = None
        self.assertTrue(cap._needs_swap())
        self.vm.models.run_detect.return_value = faces[:1]
        run()
        self.vm.models.run_recognize.assert_called_once()
        self.assertEqual(self.vm.swap_core.call_args.args[2], 2)
