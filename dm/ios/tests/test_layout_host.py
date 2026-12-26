"""The iOS picture layout (DmLayout.h) on this Mac, without a Simulator: Fit, Fill, Stretch and Custom viewport, the splits that keep the picture fitted,
and where a touch lands on the game's touch screen in each. DmLayout.h is pure functions of rectangles, so a Mac Catalyst build of a small program runs them;
the Duo harness (dm/ios/tests/duo) covers the same functions with the gamepad and the root view controller in the Simulator. Skipped where Xcode's Catalyst SDK is missing."""
import platform
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

IOS = Path(__file__).resolve().parents[1]

PROGRAM = r'''
#import "DmLayout.h"
#include <stdio.h>
static void rect(const char *name, CGRect r) { printf("%s %.3f %.3f %.3f %.3f\n", name, r.origin.x, r.origin.y, r.size.width, r.size.height); }
static void point(const char *name, CGPoint p) { printf("%s %.4f %.4f\n", name, p.x, p.y); }
int main(void) {
    CGRect phone = CGRectMake(0, 0, 844, 390), ipad = CGRectMake(0, 0, 1024, 768), portrait = CGRectMake(0, 0, 390, 844);
    DmLayout fit = dm_layout(phone, UIEdgeInsetsZero, NO, CGRectNull, DM_PICTURE_16_9);
    rect("fit", fit.game);
    rect("fill", dm_layout_picture(fit, phone, YES, DM_PICTURE_16_9).game);
    rect("fill_off", dm_layout_picture(fit, phone, NO, DM_PICTURE_16_9).game);
    rect("fill_ipad", dm_layout_picture(dm_layout(ipad, UIEdgeInsetsZero, NO, CGRectNull, DM_PICTURE_16_9), ipad, YES, DM_PICTURE_16_9).game);
    rect("fill_4_3", dm_layout_picture(fit, phone, YES, 4.0 / 3.0).game);
    DmLayout stretch = dm_layout_stretch(fit, phone);
    rect("stretch", stretch.game); rect("stretch_controls", stretch.controls);
    DmLayout split = dm_layout(portrait, UIEdgeInsetsMake(59, 0, 34, 0), NO, CGRectNull, DM_PICTURE_16_9);
    rect("split", split.game);
    rect("split_fill", dm_layout_picture(split, portrait, YES, DM_PICTURE_16_9).game);
    rect("split_stretch", dm_layout_stretch(split, portrait).game);
    DmLayout tabletop = dm_layout(phone, UIEdgeInsetsZero, YES, CGRectMake(0, 180, 844, 24), DM_PICTURE_16_9);
    rect("tabletop", tabletop.game); rect("tabletop_stretch", dm_layout_stretch(tabletop, phone).game);
    rect("pad_only_stretch", dm_layout_stretch(dm_layout_pad_only(phone), phone).game);
    rect("pad_only_fill", dm_layout_picture(dm_layout_pad_only(phone), phone, YES, DM_PICTURE_16_9).game);
    DmLayout custom = dm_layout_custom_picture(fit, phone, 0.6, 1, -1);
    rect("custom", custom.game);
    printf("custom_begins_outside %d\n", dm_game_touch_begins(custom, CGPointMake(10, 380)));
    printf("stretch_begins_corner %d\n", dm_game_touch_begins(stretch, CGPointMake(10, 380)));
    printf("fill_begins_corner %d\n", dm_game_touch_begins(dm_layout_picture(fit, phone, YES, DM_PICTURE_16_9), CGPointMake(10, 380)));
    point("touch_fit_bar", dm_game_touch_point(fit.game, CGPointMake(30, 195)));
    point("touch_fill_top", dm_game_touch_point(dm_layout_picture(fit, phone, YES, DM_PICTURE_16_9).game, CGPointMake(422, 0)));
    point("touch_stretch", dm_game_touch_point(stretch.game, CGPointMake(30, 360)));
    printf("values %d %d %d %d %d %d\n", dm_picture_fill("fill"), dm_picture_fill("stretch"), dm_picture_fill(NULL), dm_picture_stretch("stretch"), dm_picture_stretch("fit"), dm_picture_stretch(NULL));
    return 0;
}
'''


def run_program():
    sdk = subprocess.run(['xcrun', '--sdk', 'macosx', '--show-sdk-path'], capture_output=True, text=True)
    frameworks = Path(sdk.stdout.strip()) / 'System/iOSSupport/System/Library/Frameworks'
    if sdk.returncode or not (frameworks / 'UIKit.framework').exists():
        raise unittest.SkipTest('no Mac Catalyst SDK (Xcode)')
    with tempfile.TemporaryDirectory() as tmp:
        src, exe = Path(tmp) / 'layout.m', Path(tmp) / 'layout'
        src.write_text(PROGRAM)
        build = subprocess.run(['xcrun', 'clang', '-fobjc-arc', '-target', 'arm64-apple-ios17.0-macabi', '-isysroot', sdk.stdout.strip(), '-iframework', str(frameworks),
                                '-I', str(IOS / 'Sources'), str(src), '-framework', 'UIKit', '-framework', 'CoreGraphics', '-o', str(exe)], capture_output=True, text=True)
        if build.returncode:
            raise AssertionError(build.stderr)
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    return {line.split()[0]: [float(v) for v in line.split()[1:]] for line in out.splitlines()}


@unittest.skipUnless(platform.system() == 'Darwin' and shutil.which('xcrun'), 'needs Xcode on a Mac')
class PictureLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v = run_program()

    def assertRect(self, name, x, y, w, h):
        for got, want in zip(self.v[name], (x, y, w, h)):
            self.assertAlmostEqual(got, want, places=2, msg=f'{name}: {self.v[name]}')

    def test_fit_fill_and_stretch_in_landscape(self):
        self.assertRect('fit', 75, 0, 693.333, 390)   # Fit: the largest 16:9 rectangle, bars at the sides
        self.assertRect('fill_off', 75, 0, 693.333, 390)
        self.assertRect('fill', 0, -42.375, 844, 474.75)   # Fill: 16:9 kept, the top and bottom cropped on a wide phone
        self.assertRect('fill_ipad', -170.667, 0, 1365.333, 768)   # and the sides on a 4:3 iPad
        self.assertRect('fill_4_3', 0, -121.5, 844, 633)   # the presented picture's own shape (front_picture_shape), not always 16:9
        self.assertRect('stretch', 0, 0, 844, 390)   # Stretch: the whole view, nothing cropped
        self.assertRect('stretch_controls', 0, 0, 844, 390)

    def test_splits_tv_and_custom_keep_their_own_picture(self):
        self.assertEqual(self.v['split_fill'], self.v['split'])   # portrait keeps the picture fitted above the controls
        self.assertEqual(self.v['split_stretch'], self.v['split'])
        self.assertEqual(self.v['tabletop_stretch'], self.v['tabletop'])   # so does a half-open iPhone Duo
        self.assertRect('pad_only_stretch', 0, 0, 0, 0)   # the picture on a TV: the phone shows no picture
        self.assertRect('pad_only_fill', 0, 0, 0, 0)
        self.assertRect('custom', 428, 0, 416, 234)   # 60 %, at the right and the top

    def test_touches_land_on_the_picture_shown(self):
        self.assertEqual(self.v['custom_begins_outside'], [0])   # Custom viewport: a touch beside the picture starts no game touch
        self.assertEqual(self.v['stretch_begins_corner'], [1])   # Stretch and Fill: the picture is everywhere
        self.assertEqual(self.v['fill_begins_corner'], [1])
        self.assertEqual(self.v['touch_fit_bar'], [0, 0.5])   # Fit: a touch on a bar is clamped to the picture's edge
        self.assertAlmostEqual(self.v['touch_fill_top'][1], 42.375 / 474.75, places=3)   # Fill: the screen's top edge is below the cropped top
        self.assertAlmostEqual(self.v['touch_stretch'][0], 30 / 844, places=3)   # Stretch: normalized on the screen
        self.assertAlmostEqual(self.v['touch_stretch'][1], 360 / 390, places=3)

    def test_setting_values(self):
        self.assertEqual(self.v['values'], [1, 0, 0, 1, 0, 0])


if __name__ == '__main__':
    unittest.main()
