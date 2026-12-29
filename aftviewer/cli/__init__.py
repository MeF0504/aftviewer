#! /usr/bin/env python3
from __future__ import annotations

import os
import sys
import argparse
from pathlib import Path
from types import FunctionType
from typing import Any
from logging import getLogger
import shutil
import textwrap

from ..core import (GLOBAL_CONF, __set_filetype, __load_lib,
                    __get_opt_keys, __get_color_names,
                    print_key, print_error, cprint,
                    args_chk, get_config, get_col)
from ..core import __set_args as set_args
from ..core.__version__ import VERSION
from ..core.types import Args
from .updater import update_core
from .installer import install_viewer
from ..core import helpmsg as hm

if GLOBAL_CONF.debug:
    term_width = 80-2
else:
    term_width = shutil.get_terminal_size().columns-2

logger = getLogger(GLOBAL_CONF.logname)
__subcmds = ['help', 'version', 'update', 'libinstall',
             'config_list', 'shell_completion']


class MyHelpFormatter(argparse.RawDescriptionHelpFormatter):
    def __init__(self, prog, indent_increment=2,
                 max_help_position=24, width=term_width):
        super().__init__(prog, indent_increment, max_help_position, width)


def __chk_argv(kw: list[str], argv: list[str]) -> bool:
    for k in kw:
        if k in argv:
            return True
    return False


def get_parser_arg() -> dict[str, Any]:
    supported_type = list(GLOBAL_CONF.types.keys()).copy()
    args_desc_ori = f"""displays the contents of a file.
Supported file types ... {', '.join(supported_type)}."""
    args_ep_ori = """To see available options for each file type or details of subcommands,
please run `aftviewer - help -t TYPE | -s subcmd`."""
    args_desc = ''
    args_ep = ''
    for ad in args_desc_ori.splitlines():
        args_desc += '\n'.join(textwrap.wrap(ad, width=term_width))+'\n'
    for ae in args_ep_ori.splitlines():
        args_ep += '\n'.join(textwrap.wrap(ae, width=term_width))+'\n'
    return dict(prog='aftviewer',
                description=args_desc,
                epilog=args_ep,
                formatter_class=MyHelpFormatter,
                allow_abbrev=False,
                )


def get_args(argv: None | list[str] = None) -> Args:
    parser = argparse.ArgumentParser(**get_parser_arg())
    skip_kw = ['-']
    if (argv is None and not __chk_argv(skip_kw, sys.argv[1:])) or \
       (argv is not None and not __chk_argv(skip_kw, argv)):
        parser.add_argument('file', help='input file')
    parser.add_argument('--version', '-V', action='version',
                        version=f'%(prog)s {VERSION}')
    parser.add_argument('-t', '--type', dest='type',
                        help='specify the file type.'
                        ' See above for available file types.')
    parser.add_argument('-', help='run subcommand and exit',
                        default=None, dest='subcmd')
    tmpargs, rems = parser.parse_known_args(argv, namespace=Args())
    if tmpargs.subcmd == 'shell_completion':
        hm.__add_args_shell_cmp(parser)
    elif tmpargs.subcmd == 'update':
        hm.__add_args_update(parser)
    elif tmpargs.subcmd == 'libinstall':
        hm.__add_args_install(parser)
    elif tmpargs.subcmd == 'help':
        hm.__add_args_help(parser)
    __set_filetype(tmpargs)
    lib, err = __load_lib(tmpargs)
    if lib is not None:
        lib.add_args(parser)
    args = parser.parse_args(argv, namespace=Args())
    logger.debug(f'args: {args}')
    return args


def show_opts(filetype: str | None) -> None:
    def show_col(cname: str, filetype: str | None):
        try:
            fg, bg = get_col(cname, filetype)
            print(f'  {cname}: ', end='')
            cprint(f'{fg}, {bg}', '', fg=fg, bg=bg)
        except Exception as e:
            print(f'Failed to display color {cname} ({e})')

    def print_val(key: str, filetype: str | None):
        val = get_config(key, filetype)
        if type(val) is str:
            print(f'  {key}: "{val}"')
        elif type(val) is dict:
            print(f'  {key}: {{')
            for k, v in val.items():
                print(f'    {k}: {v}')
            print('    }')
        else:
            print(f'  {key}: {val}')

    def print_header(header: str):
        len_eq = int((term_width-len(header)-2)/2)
        fg, bg = get_col('msg_key_name')
        cprint(f'{"="*len_eq} {header} {"="*len_eq}', fg=fg, bg=bg)

    opts = __get_opt_keys()
    if filetype is not None:
        print_key(filetype)
        print_header('config')
        keys = list(set(opts['defaults'] + opts[filetype]))
        for key in keys:
            print_val(key, filetype)
        print_header('colors')
        cnames = list(set(__get_color_names('defaults')
                          + __get_color_names(filetype)))
        cnames.sort()
        for cname in cnames:
            show_col(cname, filetype)
        return

    # filetype is None -> show all.
    types = GLOBAL_CONF.types
    add_viewers = GLOBAL_CONF.add_viewers
    if len(add_viewers.keys()) != 0:
        print_key('additional viewers')
        for ft in add_viewers:
            print(f'  {ft}: {types[ft]}')
    print_header('config')
    print_key('defaults')
    for key in opts['defaults']:
        print_val(key, 'defaults')
    opts.pop('defaults')
    for ft in opts:
        if len(opts[ft]) != 0:
            print_key(ft)
            for key in opts[ft]:
                print_val(key, ft)
    print_header('colors')
    print_key('defaults')
    for cname in __get_color_names('defaults'):
        show_col(cname, 'defaults')
    for ft in opts:
        cnames = __get_color_names(ft)
        if len(cnames) != 0:
            print_key(ft)
            for cname in cnames:
                show_col(cname, ft)


def set_shell_comp(args: Args) -> bool:
    base_dir = Path(__file__).parent.parent
    if args_chk(args, 'bash'):
        sh_cmp_file = base_dir/'shell-completion/completion.bash'
    elif args_chk(args, 'zsh'):
        sh_cmp_file = base_dir/'shell-completion/completion.zsh'
    else:
        print('Please specify shell (--bash or --zsh).')
        return False
    with open(sh_cmp_file, 'r') as f:
        for line in f:
            print(line, end='')
    return True


def update(branch: str, test: bool) -> bool:
    url = 'https://github.com/MeF0504/aftviewer'
    pip_opt = [f'aftviewer @ git+{url}@{branch}']
    ret = update_core(pip_opt, test)
    return ret


def update_packages(ftype: str, test: bool) -> bool:
    add_viewers = GLOBAL_CONF.add_viewers
    ok_cmt = 'Requirement file is not found.' + \
        ' Requirements may already be satisfied.'
    if ftype in add_viewers:
        libpath = Path(add_viewers[ftype][1])
        req_file = libpath/'requirements.txt'
        logger.info(f'requirement file: {req_file}')
        if not req_file.is_file():
            print(ok_cmt)
            return True
        pip_opt = ['-r', str(req_file)]
        ret = update_core(pip_opt, test)
        return ret
    else:
        print(ok_cmt)
        return True


def show_version():
    print(f'''aftviewer: {VERSION}
  Python version: {sys.version}
      @ {sys.executable}
  command: {sys.argv[0]}
  source: {__file__}
''')
    if len(GLOBAL_CONF.add_viewers) > 0:
        print('--- additional viewers ---')
        for ty, info in GLOBAL_CONF.add_viewers.items():
            name = os.path.basename(info[1])
            print(f'    {ty} ({name}): v{info[0]}')
    if len(GLOBAL_CONF.add_image_viewers) > 0:
        print('--- additional image viewers ---')
        for ty, info in GLOBAL_CONF.add_image_viewers.items():
            name = os.path.basename(info[1])
            print(f'    {ty} ({name}): v{info[0]}')


def show_help(args: Args) -> int:
    help_desc = 'Show the detailed help and available options for the filetype (-t) or subcommand (-s).'
    types = list(GLOBAL_CONF.types.keys())
    types.sort()
    help_epi = f'available types: {", ".join(types)};  '
    help_epi += f' available subcommands: {", ".join(__subcmds)}.'

    show_type = args_chk(args, 'type')
    show_subcmd = hasattr(args, 'sub_cmd') and args.sub_cmd is not None
    if show_type and show_subcmd:
        print('--type and --subcmd cannot be used together.')
        return 2
    elif show_type:
        lib, err = __load_lib(args)
        if lib is None:
            print_error(f'Failed to load the library ({err}).')
            return 3
        else:
            if hasattr(lib, 'show_help') and \
               type(lib.show_help) is FunctionType:
                lib.show_help()
            else:
                print("this type does not support showing help.")
            return 0
    elif show_subcmd:
        prog = f'aftviewer - {args.sub_cmd}'
        description = ''
        epilog = None
        add_args = None
        if args.sub_cmd not in __subcmds:
            print('incorrect subcommand.'
                  f' Please choose from {", ".join(__subcmds)}.')
            return 2
        elif args.sub_cmd == 'help':
            add_args = hm.__add_args_help2
            description = help_desc
            epilog = help_epi
        elif args.sub_cmd == 'update':
            add_args = hm.__add_args_type
            description = 'Run the update for this software. If TYPE is specified, install/update the packages required for TYPE.'
        elif args.sub_cmd == 'libinstall':
            add_args = hm.__add_args_install
            description = 'Install/update additional viewers/image viewers.'
        elif args.sub_cmd == 'config_list':
            add_args = hm.__add_args_type
            description = 'Show the current optional configuration. If TYPE is specified, show the configuration for that TYPE.'
        elif args.sub_cmd == 'version':
            add_args = None
            description = 'Show detailed version information.'
        elif args.sub_cmd == 'shell_completion':
            add_args = hm.__add_args_shell_cmp
            description = 'Show the completion script for bash/zsh. Please use redirection, e.g., `aftviewer - shell_completion --SHELL >> SHELLrc`.'
        else:
            print('The help message for this subcommand is not prepared yet.')
            return 0
        parser = argparse.ArgumentParser(description=description,
                                         prog=prog, epilog=epilog,
                                         add_help=False)
        if add_args is not None:
            add_args(parser)
        print(parser.format_help())
        return 0
    else:
        prog = 'aftviewer - help'
        parser = argparse.ArgumentParser(description=help_desc,
                                         prog=prog, epilog=help_epi,
                                         add_help=False)
        hm.__add_args_help2(parser)
        print(parser.format_help())
        return 0


def run_subcmd(args: Args) -> int:
    if args.subcmd == 'config_list':
        show_opts(args.type)
        return 0
    elif args.subcmd == 'shell_completion':
        ret = set_shell_comp(args)
        return 0 if ret else 2
    elif args.subcmd == 'update':
        # update はversionが変わらないと作用しないっぽい。
        # branch を切り替えるにもversionの違いが必要そう
        if args.type is None:
            ret = update(args.branch, args.test)
            return 0 if ret else 2
        else:
            ret = update_packages(args.type, args.test)
            return 0 if ret else 2
    elif args.subcmd == 'help':
        return show_help(args)
    elif args.subcmd == 'version':
        show_version()
        return 0
    elif args.subcmd == 'libinstall':
        return install_viewer(args)
    else:
        print_error(f'Invalid subcommand: {args.subcmd}.'
                    f' Please choose from {", ".join(__subcmds)}.')
        return 2


def main() -> int:
    """
    Error code:
        1: file not found
        2: Invalid input
        3: failed to load library
    """
    args = get_args()
    set_args(args)
    if not (args.type is None or args.type in GLOBAL_CONF.types):
        supported_type = ', '.join(list(GLOBAL_CONF.types.keys()).copy())
        print(f'Please specify the type from {supported_type}.')
        print_error(f'invalid file type: {args.type}.')
        return 2

    if args.subcmd is not None:
        ret = run_subcmd(args)
        return ret

    fpath = Path(args.file).expanduser()
    if not fpath.exists():
        print("file doesn't exists!")
        return 1
    if fpath.is_dir():
        print(f'{fpath} is a directory.')
        return 1

    __set_filetype(args)

    if args.type == 'text':
        if ('LANG' in os.environ) and ('ja_JP' in os.environ['LANG']):
            print('vimでも使ってろ！')
        else:
            print("Why Don't you use vim???")
        return 2
    elif args.type is None:
        print('This is not a supported file type.')
        return 2

    lib, err = __load_lib(args)
    if lib is None:
        print_error(f'Failed to load the library for "{args.type}" ({err}).')
        return 3
    else:
        ret = lib.main(fpath, args)
        return ret
