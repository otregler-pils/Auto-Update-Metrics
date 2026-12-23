# encoding: utf-8
###########################################################################################################
#
#  Auto Update Metrics
#  Automatically runs "Update Metrics" (Cmd+Ctrl+M) shortly after you stop editing a glyph,
#  and also updates every glyph whose metrics keys reference the edited glyph (e.g. =n, =O+10, =|n).
#
#  Toggle: Glyph menu > Auto Update Metrics
#
###########################################################################################################

from __future__ import division, print_function, unicode_literals
import re
import traceback
import objc
from GlyphsApp import Glyphs, GLYPH_MENU, UPDATEINTERFACE, MOUSEUP
from GlyphsApp.plugins import GeneralPlugin
from AppKit import NSMenuItem, NSEvent, NSOnState, NSOffState
from Foundation import NSObject

DEFAULTS_KEY = "com.pilstype.AutoUpdateMetrics.enabled"
DELAY = 0.35  # seconds of inactivity before syncing
MAX_LAYERS = 30  # ignore huge selections (e.g. select-all in Font View)
NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.\-]*")


class AutoUpdateMetrics(GeneralPlugin):

	@objc.python_method
	def settings(self):
		self.name = Glyphs.localize({
			'en': 'Auto Update Metrics',
			'cs': 'Automaticky aktualizovat metriky',
			'de': 'Metriken automatisch aktualisieren',
		})

	@objc.python_method
	def start(self):
		self.signatures = {}
		self.pending = set()  # (glyphName, masterId)
		self.isSyncing = False
		self.callbackActive = False

		Glyphs.registerDefault(DEFAULTS_KEY, True)
		self.menuItem = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(self.name, self.toggle_, "")
		self.menuItem.setTarget_(self)
		Glyphs.menu[GLYPH_MENU].append(self.menuItem)
		self.applyState()

	# ---------------------------------------------------------------- toggle

	def toggle_(self, sender):
		Glyphs.defaults[DEFAULTS_KEY] = not bool(Glyphs.defaults[DEFAULTS_KEY])
		self.applyState()

	@objc.python_method
	def applyState(self):
		enabled = bool(Glyphs.defaults[DEFAULTS_KEY])
		self.menuItem.setState_(NSOnState if enabled else NSOffState)
		if enabled and not self.callbackActive:
			self.signatures = {}
			Glyphs.addCallback(self.interfaceUpdated_, UPDATEINTERFACE)
			Glyphs.addCallback(self.interfaceUpdated_, MOUSEUP)
			self.callbackActive = True
			print("Auto Update Metrics: ON")
		elif not enabled and self.callbackActive:
			Glyphs.removeCallback(self.interfaceUpdated_, UPDATEINTERFACE)
			Glyphs.removeCallback(self.interfaceUpdated_, MOUSEUP)
			print("Auto Update Metrics: OFF")
			NSObject.cancelPreviousPerformRequestsWithTarget_selector_object_(self, "doSync:", None)
			self.callbackActive = False

	# ---------------------------------------------------------------- watching

	@objc.python_method
	def signature(self, layer):
		try:
			b = layer.bounds
			return (
				round(b.origin.x, 2), round(b.origin.y, 2),
				round(b.size.width, 2), round(b.size.height, 2),
				round(layer.width, 2),
			)
		except Exception:
			return None

	def interfaceUpdated_(self, sender):
		if self.isSyncing:
			return
		try:
			font = Glyphs.font
			if not font or not font.currentTab:
				return
			layers = font.selectedLayers or []
			if len(layers) > MAX_LAYERS:
				return
			changed = False
			for layer in layers:
				glyph = layer.parent
				if glyph is None or not layer.associatedMasterId:
					continue
				key = self.layerKey(font, layer)
				sig = self.signature(layer)
				old = self.signatures.get(key)
				self.signatures[key] = sig
				# changed shape/width (or first time seen) -> sync
				if sig != old:
					self.pending.add((glyph.name, layer.associatedMasterId))
					changed = True
			if changed:
				self.scheduleSync()
		except Exception:
			print("Auto Update Metrics error:\n" + traceback.format_exc())

	@objc.python_method
	def layerKey(self, font, layer):
		return (str(font.filepath or font.familyName), layer.parent.name, str(layer.layerId))

	@objc.python_method
	def scheduleSync(self):
		NSObject.cancelPreviousPerformRequestsWithTarget_selector_object_(self, "doSync:", None)
		self.performSelector_withObject_afterDelay_("doSync:", None, DELAY)

	# ---------------------------------------------------------------- syncing

	@objc.python_method
	def keysOf(self, glyph, layer):
		keys = []
		for obj in (layer, glyph):
			for attr in ("leftMetricsKey", "rightMetricsKey", "widthMetricsKey"):
				try:
					k = getattr(obj, attr)
				except Exception:
					k = None
				if k:
					keys.append(k)
		return keys

	@objc.python_method
	def dependents(self, font, masterId, startNames):
		"""All glyphs (in this master) whose metrics keys reference startNames, recursively."""
		refs = {}  # referenced name -> set of glyph names using it
		for g in font.glyphs:
			layer = g.layers[masterId]
			if layer is None:
				continue
			for k in self.keysOf(g, layer):
				for token in NAME_RE.findall(k):
					refs.setdefault(token, set()).add(g.name)
		result, queue = [], list(startNames)
		seen = set(startNames)
		while queue:
			name = queue.pop(0)
			for dep in sorted(refs.get(name, ())):
				if dep not in seen:
					seen.add(dep)
					result.append(dep)
					queue.append(dep)
		return result

	def doSync_(self, sender):
		# still dragging? wait until the mouse is released
		if NSEvent.pressedMouseButtons() != 0:
			self.scheduleSync()
			return
		font = Glyphs.font
		if not font or not self.pending:
			self.pending = set()
			return

		jobs, self.pending = self.pending, set()
		byMaster = {}
		for name, masterId in jobs:
			byMaster.setdefault(masterId, []).append(name)

		self.isSyncing = True
		try:
			for masterId, names in byMaster.items():
				order = list(names) + self.dependents(font, masterId, names)
				for name in order:
					glyph = font.glyphs[name]
					if glyph is None:
						continue
					layer = glyph.layers[masterId]
					if layer is None or not self.keysOf(glyph, layer):
						continue
					layer.syncMetrics()
			# remember new state so our own changes don't retrigger
			for layer in (font.selectedLayers or [])[:MAX_LAYERS]:
				if layer.parent is not None:
					self.signatures[self.layerKey(font, layer)] = self.signature(layer)
		except Exception:
			print("Auto Update Metrics error:\n" + traceback.format_exc())
		finally:
			self.isSyncing = False

	@objc.python_method
	def __del__(self):
		if getattr(self, "callbackActive", False):
			Glyphs.removeCallback(self.interfaceUpdated_, UPDATEINTERFACE)

	@objc.python_method
	def __file__(self):
		"""Please leave this method unchanged"""
		return __file__
