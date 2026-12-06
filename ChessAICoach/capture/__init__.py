from .screen_capture import ScreenCapture, CaptureWorker

# board_selector requires tkinter – import lazily so headless tests still work
def __getattr__(name):
    if name in ("BoardSelector", "select_board_region"):
        from .board_selector import BoardSelector, select_board_region
        return BoardSelector if name == "BoardSelector" else select_board_region
    raise AttributeError(name)

__all__ = [
    "ScreenCapture",
    "CaptureWorker",
    "BoardSelector",
    "select_board_region",
]
