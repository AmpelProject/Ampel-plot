#!/usr/bin/env python
# -*- coding: utf-8 -*-
# File:                Ampel-plot/ampel-plot-browse/ampel/plot/util/clipboard.py
# License:             BSD-3-Clause
# Author:              valery brinnel <firstname.lastname@gmail.com>
# Date:                16.11.2021
# Last Modified Date:  14.03.2023
# Last Modified By:    valery brinnel <firstname.lastname@gmail.com>

import platform, json, time, re, gc # type: ignore[import]

from typing import Any
from bson import ObjectId # type: ignore[import]
from pymongo.collection import Collection # type: ignore[import]
from ampel.util.recursion import walk_and_process_dict
from ampel.plot.SVGCollection import SVGCollection
from ampel.model.PlotBrowseOptions import PlotBrowseOptions
from ampel.plot.util.load import print_func, _handle_json, _gather_plots, check_right_db

if platform.system() == 'Darwin':
	import AppKit # type: ignore[import] # noqa
else:
	import pyperclip # type: ignore[import] # noqa


def read_from_clipboard(
	pbo: PlotBrowseOptions,
	default_plots_col: Collection,
	keyboard_callback: Any,
	gui_callback: Any = None,
	exit_on_interrupt: bool = True
) -> None:
	"""
	Note: method never returns unless CTRL-C is pressed or gui_callback raises KeyboardInterrupt
	"""

	recent_value = ""
	pattern = re.compile(r'(?:NumberLong|ObjectId)\((.*?)\)', re.DOTALL)
	pattern2 = re.compile(r'\/\* \d+ \*\/')

	if gui_callback is None:
		gui_callback = lambda: None

	gui_callback()
	print_func("Monitoring clipboard...")

	if platform.system() == 'Darwin':
		board = AppKit.NSPasteboard.generalPasteboard()
		get_cbc = lambda: board.changeCount()
	else:
		pyperclip.copy('')
		get_cbc = pyperclip.paste()

	try:
		while True:

			tmp_value = get_cbc()
			plots_col = None
			gui_callback()

			if tmp_value != recent_value:

				recent_value = tmp_value
				if platform.system() == 'Darwin':
					tmp_value = board.stringForType_(AppKit.NSStringPboardType)

				if not isinstance(tmp_value, str):
					continue

				if pattern2.search(tmp_value): # Morph Robot3T text-view into valid JSON
					tmp_value = pattern2.sub(',', tmp_value) + ']'
					tmp_value = '[' + (tmp_value[1:] if tmp_value[0] == ',' else tmp_value)

				try:

					# if pattern.match(tmp_value): # no time to check why it doesn't work
					if tmp_value and ("NumberLong" in tmp_value or "ObjectId" in tmp_value):
						tmp_value = re.sub(pattern, r"\1", tmp_value)

					j = json.loads(tmp_value)
					ctrl_pressed = keyboard_callback()
					scol = SVGCollection()
					if pbo.debug and ctrl_pressed:
						print_func("CTRL is pressed")

					if (
						(isinstance(j, dict) and 'svg' not in j) or
						(isinstance(j, list) and len(j) > 0 and 'svg' not in j[0])
					):
						plots: list[dict] = []
						walk_and_process_dict(
							arg = j,
							callback = _gather_plots,
							match = ['plot'],
							plots = plots,
							debug = pbo.debug
						)
					else:
						plots = j # type: ignore

					if plots:
						plots_col = default_plots_col
						if isinstance(plots, dict) and '_id' in plots:
							if 'svg' not in plots or pbo.html:
								plots_col = check_right_db(default_plots_col, ObjectId(plots['_id']))
						elif isinstance(plots, list) and '_id' in plots[0]:
							if False in {'svg' in p for p in plots} or pbo.html:
								plots_col = check_right_db(default_plots_col, ObjectId(plots[0]['_id']))
						_handle_json(plots, scol, plots_col, pbo, ctrl_pressed)

					gc.collect()
				except KeyboardInterrupt:
					raise
				except json.decoder.JSONDecodeError:
					if pbo.debug:
						import traceback
						print_func("JSONDecodeError")
						print_func(traceback.format_exc())
						print_func(tmp_value)
				except Exception:
					import traceback
					with open('error.log', 'w') as f:
						traceback.print_exc(file=f)
					print_func(traceback.format_exc())

			time.sleep(0.1)

	except KeyboardInterrupt:
		if exit_on_interrupt:
			import sys
			print_func("\nUntil next time...\n")
			sys.exit(0)
