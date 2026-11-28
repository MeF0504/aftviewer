#! /usr/bin/env python3
from __future__ import annotations

import sys
from logging import getLogger

from . import __subcmds
from ..core import GLOBAL_CONF
from ..core.image_viewer import __collect_image_viewers

logger = getLogger(GLOBAL_CONF.logname)


def main():
    logger.debug(f'argv: {sys.argv}')
    if len(sys.argv) < 2:
        return ""
    elif sys.argv[1] == 'type':
        supported_type = list(GLOBAL_CONF.types.keys()).copy()
        print(' '.join(supported_type))
    elif sys.argv[1] == 'image_viewer':
        none_iv, mod_iv, cmd_iv = __collect_image_viewers()
        print(' '.join(none_iv+mod_iv+cmd_iv))
    elif sys.argv[1] == 'subcmds':
        print(' '.join(__subcmds))
    elif sys.argv[1] == 'libs':
        fys = [fy.name for fy in (GLOBAL_CONF.conf_dir/'.lib/exlibs').glob('*') if fy.is_dir()]
        print(' '.join(fys))
