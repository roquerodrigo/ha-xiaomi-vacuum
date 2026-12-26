"""Address of the Dreame action that cleans rooms."""

from .miot_action_address import MiotActionAddress


class MiotSegmentCleanAddress(MiotActionAddress):
    """
    A Dreame ``start-clean`` action: work mode plus clean-extend data inputs.

    Room cleaning sends the segment work mode on ``mode_piid`` and the JSON
    room selection on ``data_piid`` in one call.
    """

    mode_piid: int
    data_piid: int
