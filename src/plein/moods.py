"""Palettes. Paintings name their colours, so changing the mood repaints them."""
K = ("sky_top sky_low cloud cloud_shade far far_light mid mid_light near near_light "
     "shade grass_dark grass grass_light bush water mist accent").split()


def _(s):
    return dict(zip(K, ("#" + c for c in s.split())))


MOODS = {
    "day":    _("5f97dd cbe2fa eef6ff a9c9ee 7583ab c9bcc6 4b5880 65719a 2e395c 47537c 35425f 56664a 8c9850 bfc25a 26383f d5e2fa a9bbdf c2474f"),
    "dawn":   _("7d8fc9 fbd9c0 fff0e2 d9b3c0 9486b0 f0b9a6 625a8c 84739f 3a3760 574f7e 453f62 5f5a50 a08d58 e6bb6e 2f3047 ffe3d0 dcb9c4 d2503f"),
    "dusk":   _("39417f f5a26b ffcf9c b56c84 6b5688 ee9a75 463c6d 6a5386 241f45 3d3260 2f2a50 4a4149 8a6447 e0954f 1e1c38 ffc79a b97a93 f0c25a"),
    "night":  _("101b3f 3d5a8a 8fa6cc 46608f 33476f 7f95bd 223358 344a75 101a35 1e2c50 162443 1f3a48 34565a 6f9489 0c1a2a b9cdf0 4b689a f2b84b"),
    "autumn": _("7fa9cf e9e3d2 fbf5ea c2c6cc 8a8fa6 d8c3b4 5f6079 7f7a8b 393a52 55526a 48414f 6d5a3a b0803a e2ab48 5a3530 dfe8ee c4c3c8 b83e30"),
    "winter": _("7ca3cc dfe9f2 ffffff bccfe2 8a9dbe eaf0f8 5d7199 8397ba 35466a 51648a 6d84ab 8fa6c6 c3d3e6 f6f9fd 2c3f52 7fa6c4 c3d2e4 c0453f"),
    "alpine": _("6f9cc8 ece6d8 fdf8ee bccbdd 8d9cc0 f1e4da 55658f 7586ad 33416a 4c5c88 7b8fbd a3b4d4 d3dbe9 fff3df 22384a d5e2fa d3dbe8 c2413c"),
    "storm":  _("4a5566 a9b3b6 c5cccd 6d7985 66727f 9aa3a5 44505c 5f6b76 272f3a 414c57 323b45 3f4d40 64734a 9aa05a 1f2a2c c3d0d4 8d999e c9583c"),
    "desert": _("5b9ac9 f3dcb8 fff6e6 dcc6b4 b58a83 efc09a 8f5a55 b07468 57353f 7a4c4e 7a4a48 a9683f d08d4b f1bd6c 55502f a7d0d0 e3bd9f 2f6f7a"),
}
