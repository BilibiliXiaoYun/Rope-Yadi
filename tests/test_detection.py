"""Regression tests for the det_10g 7200 / 12800 pre-bind failure."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

import torch
from rope.yadi.detection import compatible_detect, detection_message, retina_outputs


class DetectionTests(TestCase):
    def test_480_uses_runtime_output_sizes(self):
        binding = Mock()
        session = Mock()
        session.io_binding.return_value = binding
        actual = [torch.empty(n, c) for c in (1, 4, 10) for n in (7200, 1800, 450)]
        outputs = []
        for tensor in actual:
            item = Mock()
            item.shape.return_value = list(tensor.shape)
            outputs.append(item)
        binding.get_outputs.return_value = outputs
        binding.copy_outputs_to_cpu.return_value = [t.numpy() for t in actual]
        scores, boxes, points = retina_outputs(session, torch.empty(1, 3, 480, 480), None)
        self.assertEqual(binding.bind_output.call_count, 9)
        for call in binding.bind_output.call_args_list:
            self.assertEqual(len(call.args), 3)
        self.assertEqual(scores[0].shape, (7200, 1))
        self.assertEqual(boxes[1].shape, (1800, 4))
        self.assertEqual(points[2].shape, (450, 10))

    def test_native_640_binds_exact_buffers(self):
        binding = Mock()
        session = Mock()
        session.io_binding.return_value = binding
        retina_outputs(session, torch.empty(1, 3, 640, 640), None)
        self.assertEqual(binding.bind_output.call_args_list[0].args[4], (12800, 1))
        binding.get_outputs.assert_not_called()

    def test_retry_remembered_only_by_incompatible_session(self):
        session = SimpleNamespace()
        mismatch = RuntimeError("Got invalid dimensions for output: 448 Got: 7200 Expected: 12800")
        fn = Mock(side_effect=[mismatch, [], [], []])
        compatible_detect(session, 480, fn)
        compatible_detect(session, 416, fn)
        compatible_detect(SimpleNamespace(), 320, fn)
        self.assertEqual([c.args[0] for c in fn.call_args_list], [480, 640, 640, 320])
        self.assertIn("640", detection_message(mismatch))

    def test_never_retry_memory_failure_or_empty_frame(self):
        session = SimpleNamespace()
        fn = Mock(side_effect=RuntimeError("CUDA out of memory"))
        with self.assertRaisesRegex(RuntimeError, "out of memory"):
            compatible_detect(session, 480, fn)
        fn.assert_called_once_with(480)
        self.assertIn("显存不足", detection_message(fn.side_effect))
        fn = Mock(return_value=[])
        self.assertEqual(compatible_detect(session, 480, fn), [])
        fn.assert_called_once_with(480)
