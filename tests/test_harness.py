"""The harness itself: what the docstring of `tests/harness.py` claims, shown to work."""

from __future__ import annotations

from imgui_bundle import imgui

from harness import Sim


def test_click_reaches_a_button(sim: Sim) -> None:
    clicks: list[int] = []

    def body() -> bool:
        pressed = imgui.button("Go", imgui.ImVec2(100.0, 40.0))
        if pressed:
            clicks.append(sim.frame_count)
        return pressed

    sim.frame(body)  # lay the window out first
    assert sim.click((50.0, 30.0), body)
    assert len(clicks) == 1


def test_click_elsewhere_misses(sim: Sim) -> None:
    sim.frame(lambda: imgui.button("Go", imgui.ImVec2(100.0, 40.0)))
    assert not sim.click((500.0, 400.0), lambda: imgui.button("Go", imgui.ImVec2(100.0, 40.0)))


def test_key_events_arrive_over_frames(sim: Sim) -> None:
    seen: list[bool] = []

    def body() -> None:
        seen.append(imgui.is_key_down(imgui.Key.space))

    sim.tap(imgui.Key.space, body, hold=2)
    assert seen == [True, True, False]


def test_wheel_scrolls_a_hovered_child(sim: Sim) -> None:
    offsets: list[float] = []

    def body() -> None:
        imgui.begin_child("area", imgui.ImVec2(300.0, 100.0))
        for i in range(50):
            imgui.text(f"row {i}")
        offsets.append(imgui.get_scroll_y())
        imgui.end_child()

    sim.frame(body)
    sim.mouse_move(50.0, 50.0)
    sim.frame(body)
    sim.wheel(dy=-3.0)
    sim.frames(3, body)
    assert offsets[-1] > 0.0


def test_close_recovers_an_open_frame() -> None:
    s = Sim()
    imgui.new_frame()
    imgui.begin("left open")
    s.close()
    assert imgui.get_current_context() is None
    s.close()  # twice is fine
