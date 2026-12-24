"""Synthetic RGB and alpha tests. No model weights, photos or CUDA required."""
from unittest import TestCase
from unittest.mock import patch

import torch

from rope.yadi.realism import match
from rope.yadi.profiles import PROFILES, profile_name


def blend(*, tone=0, light=0, detail=0, grain=0, motion=0, smooth=0):
    return dict(YadiEnabledSwitch=True, YadiToneSlider=tone, YadiLightSlider=light,
                YadiDetailSlider=detail, YadiGrainSlider=grain,
                YadiMotionSlider=motion, YadiSmoothSlider=smooth)


class TestRealism(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workers = torch.get_num_threads()
        torch.set_num_threads(2)

    @classmethod
    def tearDownClass(cls):
        torch.set_num_threads(cls.workers)

    def setUp(self):
        self.x = torch.full((3, 128, 128), 117.)
        self.mask = torch.ones_like(self.x[:1])
        self.random = torch.randn(self.mask.shape, generator=torch.Generator().manual_seed(724))

    def test_disable_zero_and_empty_alpha(self):
        ref = self.x + self.random
        for settings in ({}, blend(), dict(blend(tone=100), YadiEnabledSwitch=False)):
            self.assertIs(match(self.x, ref, self.mask, settings), self.x)
        for name, settings in PROFILES.items():
            self.assertEqual(name, profile_name(settings))
            alpha = torch.zeros_like(self.mask)
            result = match(self.x, ref, alpha, settings)
            self.assertTrue(torch.isfinite(result).all())
            self.assertTrue(torch.equal(result * alpha + ref * (1 - alpha), ref))

    def test_rgb_bias_mask_and_limits(self):
        ref = self.x + torch.tensor([15., -11., 8.])[:, None, None]
        self.mask[:, :, :64] = 0
        ref[:, :, :64] = 0
        result = match(self.x, ref, self.mask, blend(tone=100))
        out = result * self.mask + ref * (1 - self.mask)
        torch.testing.assert_close(out, ref)
        limited = match(self.x, self.x + 125, self.mask, blend(tone=160))
        self.assertLessEqual(float((limited - self.x).max()), 45.)
        self.assertEqual(float(self.x.min()), 117.)

    def test_lighting_and_sharpness(self):
        ref = self.x + torch.linspace(-21, 21, 128)
        out = match(self.x, ref, self.mask, blend(light=100))
        self.assertLess((out-ref).abs().mean(), (self.x-ref).abs().mean() * .23)
        rough = self.x + self.random * 9
        out = match(rough, self.x, self.mask, blend(detail=100))
        self.assertLess(out.std(), rough.std() * .6)
        ref = self.x + torch.arange(128)[:, None] % 2 * 30
        softened = match(rough, ref, self.mask, blend(motion=100))
        self.assertLess(softened.std(), rough.std())

    def test_grain_tracks_original_not_random(self):
        opts = blend(grain=100)
        ref = self.x + self.random
        a = match(self.x, ref, self.mask, opts)
        b = match(self.x, ref, self.mask, opts)
        self.assertTrue(torch.equal(a, b))
        self.assertGreater(((a-self.x) * self.random).mean(), .3)
        torch.testing.assert_close(match(self.x, self.x, self.mask, opts), self.x)

    @patch('rope.yadi.realism.time.monotonic', return_value=1.)
    def test_live_reset(self, clock):
        opts = blend(tone=100, smooth=100)
        state = {}
        match(self.x, self.x + 5, self.mask, opts, state=state)
        ref = self.x + 10
        out = match(self.x, ref, self.mask, opts, state=state)
        self.assertTrue(5 < (out-self.x).mean() < 10)
        torch.testing.assert_close(match(self.x, ref, self.mask, opts, state=state, epoch=1), ref)
        ref += 2
        moved = match(self.x, ref, self.mask, opts, state=state, epoch=1, center=(.5, .6))
        torch.testing.assert_close(moved, ref)
        clock.return_value = 2.
        ref -= 4
        out = match(self.x, ref, self.mask, opts, state=state, epoch=1, center=(.5, .6))
        torch.testing.assert_close(out, ref)

    def test_profiles_uint8_in_gamut(self):
        for settings in PROFILES.values():
            varied = (self.x + self.random*90).clamp(0,255).byte()
            result = match(varied, varied.flip(-1), self.mask, settings)
            self.assertEqual(result.shape, self.x.shape)
            self.assertTrue(((result >= 0) & (result <= 255)).all())
