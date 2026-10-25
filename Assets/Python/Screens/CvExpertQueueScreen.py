## Expert Queue screen
##
## Central, ordered list of the experts the player wants trained (see CvPlayer::m_aExpertQueue).
## When a student graduates, its school trains the first entry it can, and the expert gets a
## go-to order to the queued colony. There the player assigns it.
##
## OOS safety: this screen never changes game state directly. Every change is sent as a
## PLAYER_ACTION_EXPERT_* network action. The screen redraws when the queue revision changes.
##
## Python 2.4: no conditional expressions (a if b else c).

from CvPythonExtensions import *
import CvUtil
import CvScreenEnums

gc = CyGlobalContext()
ArtFileMgr = CyArtFileMgr()
localText = CyTranslator()

# button tags (widget data1)
BTN_TOP = 1
BTN_UP = 2
BTN_DOWN = 3
BTN_BOTTOM = 4
BTN_REMOVE = 5
BTN_CLEAR = 6
# kinds of rows in the "add" table
ROW_ADD_JOB = 11
ROW_ADD_FREE = 12

# CvCity::ExpertQueueSkipReason
SKIP_FITS = 0
SKIP_NO_GOLD = 4

NO_COLONY = -1
TRAVEL_OPTIONS = [-1, 1, 2, 3, 4, 5, 6, 8, 10, 15]
MOVE_FAR = 1000 # "to top"/"to bottom": the DLL clamps the position

class CvExpertQueueScreen:
	"Expert Queue"

	def __init__(self):
		self.SCREEN_NAME = "ExpertQueueScreen"
		self.BACKGROUND_ID = "ExpertQueueBackground"
		self.QUEUE_TABLE = "ExpertQueueTable"
		self.ADD_TABLE = "ExpertQueueAddTable"
		self.CITY_DROPDOWN = "ExpertQueueCityDropDown"
		self.LEVEL_DROPDOWN = "ExpertQueueLevelDropDown"
		self.TRAVEL_DROPDOWN = "ExpertQueueTravelDropDown"
		self.iSelectedID = -1
		self.iCityID = NO_COLONY
		self.iRevision = -1
		self.iPlayer = -1
		self.lQueueRows = [] # table row -> queue entry ID
		self.lAddRows = []   # table row -> (row kind, profession or unit)

	def getScreen(self):
		return CyGInterfaceScreen(self.SCREEN_NAME, CvScreenEnums.EXPERT_QUEUE_SCREEN)

	def getPlayer(self):
		return gc.getPlayer(self.iPlayer)

	def interfaceScreen(self, iCityID):
		screen = self.getScreen()
		if screen.isActive():
			return

		self.iPlayer = gc.getGame().getActivePlayer()
		player = self.getPlayer()
		self.iSelectedID = -1
		self.iCityID = NO_COLONY
		if iCityID >= 0 and not player.getCity(iCityID).isNone():
			self.iCityID = iCityID

		# a big window in the middle of the screen; the city screen stays open behind it
		# (same technique as the trade routes advisor). All coordinates below are window coordinates.
		iScreenW = screen.getXResolution()
		iScreenH = screen.getYResolution()
		self.XResolution = min(iScreenW - 40, max(1000, iScreenW * 90 / 100))
		self.YResolution = min(iScreenH - 40, max(680, iScreenH * 88 / 100))

		screen.setRenderInterfaceOnly(False)
		screen.showScreen(PopupStates.POPUPSTATE_IMMEDIATE, False)
		screen.setDimensions((iScreenW - self.XResolution) / 2, (iScreenH - self.YResolution) / 2, self.XResolution, self.YResolution)
		screen.showWindowBackground(False)
		screen.addDDSGFC(self.BACKGROUND_ID, "Art/Interface/Screens/TradeRoutes/Background.dds", 0, 0, self.XResolution, self.YResolution, WidgetTypes.WIDGET_GENERAL, -1, -1)
		screen.addDDSGFC("ExpertQueueTopPanel", ArtFileMgr.getInterfaceArtInfo("INTERFACE_SCREEN_TITLE").getPath(), 0, 0, self.XResolution, 55, WidgetTypes.WIDGET_GENERAL, -1, -1)
		screen.addDDSGFC("ExpertQueueBottomPanel", ArtFileMgr.getInterfaceArtInfo("INTERFACE_SCREEN_TAB_OFF").getPath(), 0, self.YResolution - 55, self.XResolution, 55, WidgetTypes.WIDGET_GENERAL, -1, -1)
		szBorder = "Art/Interface/Screens/TradeRoutes/Pixel.dds"
		iBorder = 2
		screen.addDDSGFC("ExpertQueueBorderTop", szBorder, 0, 0, self.XResolution, iBorder, WidgetTypes.WIDGET_GENERAL, -1, -1)
		screen.addDDSGFC("ExpertQueueBorderBottom", szBorder, 0, self.YResolution - iBorder, self.XResolution, iBorder, WidgetTypes.WIDGET_GENERAL, -1, -1)
		screen.addDDSGFC("ExpertQueueBorderLeft", szBorder, 0, 0, iBorder, self.YResolution, WidgetTypes.WIDGET_GENERAL, -1, -1)
		screen.addDDSGFC("ExpertQueueBorderRight", szBorder, self.XResolution - iBorder, 0, iBorder, self.YResolution, WidgetTypes.WIDGET_GENERAL, -1, -1)

		szTitle = u"<font=4b>" + localText.getText("TXT_KEY_EXPERT_QUEUE_SCREEN_TITLE", ()).upper() + u"</font>"
		screen.setText("ExpertQueueTitle", "Background", localText.changeTextColor(szTitle, ColorTypes.COLOR_FONT_CREAM), CvUtil.FONT_CENTER_JUSTIFY, self.XResolution / 2, 4, 0, FontTypes.TITLE_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
		screen.setText("ExpertQueueExit", "Background", u"<font=4>" + localText.getText("TXT_KEY_PEDIA_SCREEN_EXIT", ()).upper() + u"</font>", CvUtil.FONT_RIGHT_JUSTIFY, self.XResolution - 30, self.YResolution - 36, 0, FontTypes.TITLE_FONT, WidgetTypes.WIDGET_CLOSE_SCREEN, -1, -1)
		screen.setActivation("ExpertQueueExit", ActivationTypes.ACTIVATE_MIMICPARENTFOCUS)

		# layout: queue on the left, "add" panel on the right
		self.MARGIN = 20
		self.TOP = 70
		self.BUTTON_H = 30
		self.LEFT_W = self.XResolution * 58 / 100
		self.RIGHT_X = self.MARGIN * 2 + self.LEFT_W
		self.RIGHT_W = self.XResolution - self.RIGHT_X - self.MARGIN
		self.BOTTOM = self.YResolution - 70
		self.QUEUE_H = self.BOTTOM - self.TOP - (self.BUTTON_H + 10) - 50
		self.SUMMARY_Y = self.TOP + self.QUEUE_H + 6

		# queue action buttons
		iButtonW = (self.LEFT_W - 5 * 6) / 6
		iY = self.SUMMARY_Y + 50
		iX = self.MARGIN
		for (iTag, szKey) in [(BTN_TOP, "TXT_KEY_EXPERT_QUEUE_TOP"), (BTN_UP, "TXT_KEY_EXPERT_QUEUE_UP"), (BTN_DOWN, "TXT_KEY_EXPERT_QUEUE_DOWN"), (BTN_BOTTOM, "TXT_KEY_EXPERT_QUEUE_BOTTOM"), (BTN_REMOVE, "TXT_KEY_EXPERT_QUEUE_REMOVE"), (BTN_CLEAR, "TXT_KEY_EXPERT_QUEUE_CLEAR")]:
			screen.setButtonGFC("ExpertQueueButton" + str(iTag), localText.getText(szKey, ()), "", iX, iY, iButtonW, self.BUTTON_H, WidgetTypes.WIDGET_GENERAL, iTag, -1, ButtonStyles.BUTTON_STYLE_STANDARD)
			iX += iButtonW + 6

		self.drawContents()
		return 0

	def drawContents(self):
		self.iRevision = self.getPlayer().getExpertQueueRevision()
		self.drawQueue()
		self.drawAddPanel()

	# ---------------------------------------------------------------- queue

	def countSchools(self, lCities, iUnit, iCity):
		# schools that can train this entry within their level and travel limits (gold aside)
		iCount = 0
		for pSchool in lCities:
			iReason = pSchool.getExpertQueueSkipReason(iUnit, iCity)
			if iReason == SKIP_FITS or iReason == SKIP_NO_GOLD:
				iCount += 1
		return iCount

	def drawQueue(self):
		screen = self.getScreen()
		player = self.getPlayer()

		# drop a selection that no longer exists
		bFound = False
		for i in range(player.getExpertQueueSize()):
			if player.getExpertQueueEntryID(i) == self.iSelectedID:
				bFound = True
		if not bFound:
			self.iSelectedID = -1

		iW = self.LEFT_W
		screen.addTableControlGFC(self.QUEUE_TABLE, 7, self.MARGIN, self.TOP, iW, self.QUEUE_H, True, False, 32, 32, TableStyles.TABLE_STYLE_STANDARD)
		screen.setStyle(self.QUEUE_TABLE, "Table_StandardCiv_Style")
		screen.enableSelect(self.QUEUE_TABLE, True)
		iColW = iW - 40 - 20
		screen.setTableColumnHeader(self.QUEUE_TABLE, 0, u"#", 40)
		screen.setTableColumnHeader(self.QUEUE_TABLE, 1, localText.getText("TXT_KEY_EXPERT_QUEUE_COL_EXPERT", ()), iColW * 23 / 100)
		screen.setTableColumnHeader(self.QUEUE_TABLE, 2, localText.getText("TXT_KEY_EXPERT_QUEUE_COL_TARGET", ()), iColW * 16 / 100)
		screen.setTableColumnHeader(self.QUEUE_TABLE, 3, localText.getText("TXT_KEY_EXPERT_QUEUE_COL_JOB", ()), iColW * 20 / 100)
		screen.setTableColumnHeader(self.QUEUE_TABLE, 4, localText.getText("TXT_KEY_EXPERT_QUEUE_COL_SCHOOLS", ()), iColW * 9 / 100)
		screen.setTableColumnHeader(self.QUEUE_TABLE, 5, localText.getText("TXT_KEY_EXPERT_QUEUE_COL_STUDENT", ()), iColW * 22 / 100)
		screen.setTableColumnHeader(self.QUEUE_TABLE, 6, localText.getText("TXT_KEY_EXPERT_QUEUE_COL_COST", ()), iColW * 10 / 100)

		lCities = self.getCities()
		# [number of students, (school city ID, turns to graduation) per entry]: the student expected to fill it
		lPlan = player.getExpertQueueStudentPlan()
		iNumStudents = lPlan[0]
		iCovered = 0
		iTotalCost = 0
		self.lQueueRows = []
		for i in range(player.getExpertQueueSize()):
			iID = player.getExpertQueueEntryID(i)
			iUnit = player.getExpertQueueUnit(i)
			iCity = player.getExpertQueueCity(i)
			iProfession = player.getExpertQueueProfession(i)
			iPlot = player.getExpertQueuePlot(i)

			szTarget = localText.getText("TXT_KEY_EXPERT_QUEUE_NO_TARGET", ())
			szJob = u""
			if iCity != -1:
				pCity = player.getCity(iCity)
				if not pCity.isNone():
					szTarget = pCity.getName()
				if iProfession >= 0:
					szJob = gc.getProfessionInfo(iProfession).getDescription()
					if gc.getProfessionInfo(iProfession).isWorkPlot() and iPlot < 0:
						szJob += u" (" + localText.getText("TXT_KEY_EXPERT_QUEUE_ANY_FIELD", ()) + u")"
				else:
					szJob = localText.getText("TXT_KEY_EXPERT_QUEUE_NO_JOB", ())

			iSchools = self.countSchools(lCities, iUnit, iCity)
			szSchools = u"%d" % iSchools
			if iSchools == 0:
				szSchools = localText.changeTextColor(szSchools, ColorTypes.COLOR_RED)

			# student: green if a student in a school is expected to become this expert, red if over-queued
			(iSchoolID, iTurns) = lPlan[i + 1]
			pSchool = None
			if iSchoolID >= 0:
				pSchool = player.getCity(iSchoolID)
				if pSchool.isNone():
					pSchool = None
			if pSchool != None:
				iCovered += 1
				szStudent = localText.changeTextColor(localText.getText("TXT_KEY_EXPERT_QUEUE_STUDENT_CELL", (pSchool.getName(), iTurns)), ColorTypes.COLOR_GREEN)
			else:
				szStudent = localText.changeTextColor(localText.getText("TXT_KEY_EXPERT_QUEUE_STUDENT_NONE", ()), ColorTypes.COLOR_RED)

			iCost = self.getCost(lCities, pSchool, iUnit, iCity)
			szCost = u"-"
			if iCost >= 0:
				iTotalCost += iCost
				szCost = u"%d%c" % (iCost, CyGame().getSymbolID(FontSymbols.GOLD_CHAR))

			szNumber = u"%d" % (i + 1)
			szExpert = gc.getUnitInfo(iUnit).getDescription()
			if iID == self.iSelectedID:
				szNumber = localText.changeTextColor(u"> " + szNumber, ColorTypes.COLOR_YELLOW)
				szExpert = localText.changeTextColor(szExpert, ColorTypes.COLOR_YELLOW)

			# WIDGET_EXPERT_QUEUE with data1 = entry ID: hover help only (data2 = 1: list of schools)
			screen.appendTableRow(self.QUEUE_TABLE)
			screen.setTableRowHeight(self.QUEUE_TABLE, i, 32)
			screen.setTableText(self.QUEUE_TABLE, 0, i, szNumber, "", WidgetTypes.WIDGET_EXPERT_QUEUE, iID, 0, CvUtil.FONT_CENTER_JUSTIFY)
			screen.setTableText(self.QUEUE_TABLE, 1, i, szExpert, gc.getUnitInfo(iUnit).getButton(), WidgetTypes.WIDGET_EXPERT_QUEUE, iID, 0, CvUtil.FONT_LEFT_JUSTIFY)
			screen.setTableText(self.QUEUE_TABLE, 2, i, szTarget, "", WidgetTypes.WIDGET_EXPERT_QUEUE, iID, 0, CvUtil.FONT_LEFT_JUSTIFY)
			screen.setTableText(self.QUEUE_TABLE, 3, i, szJob, "", WidgetTypes.WIDGET_EXPERT_QUEUE, iID, 0, CvUtil.FONT_LEFT_JUSTIFY)
			screen.setTableText(self.QUEUE_TABLE, 4, i, szSchools, "", WidgetTypes.WIDGET_EXPERT_QUEUE, iID, 1, CvUtil.FONT_CENTER_JUSTIFY)
			screen.setTableText(self.QUEUE_TABLE, 5, i, szStudent, "", WidgetTypes.WIDGET_EXPERT_QUEUE, iID, 0, CvUtil.FONT_LEFT_JUSTIFY)
			screen.setTableText(self.QUEUE_TABLE, 6, i, szCost, "", WidgetTypes.WIDGET_EXPERT_QUEUE, iID, 0, CvUtil.FONT_RIGHT_JUSTIFY)
			self.lQueueRows.append(iID)

		szSummary = localText.getText("TXT_KEY_EXPERT_QUEUE_SUMMARY", (iNumStudents, iCovered, player.getExpertQueueSize(), iTotalCost))
		screen.setLabel("ExpertQueueSummary", "Background", szSummary, CvUtil.FONT_LEFT_JUSTIFY, self.MARGIN, self.SUMMARY_Y, 0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
		screen.setLabel("ExpertQueueListHelp", "Background", localText.getText("TXT_KEY_EXPERT_QUEUE_LIST_HELP", ()), CvUtil.FONT_LEFT_JUSTIFY, self.MARGIN, self.SUMMARY_Y + 22, 0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)

	def getCost(self, lCities, pSchool, iUnit, iCity):
		# tuition at the school whose student is expected to take the entry; else the cheapest school
		# that can train it within its limits; else the cheapest school that can teach it at all; -1 = none
		if pSchool != None and pSchool.getSpecialistTuition(iUnit) >= 0:
			return pSchool.getSpecialistTuition(iUnit)
		iBest = -1
		iBestAny = -1
		for pCity in lCities:
			iPrice = pCity.getSpecialistTuition(iUnit)
			if iPrice < 0:
				continue
			if iBestAny < 0 or iPrice < iBestAny:
				iBestAny = iPrice
			iReason = pCity.getExpertQueueSkipReason(iUnit, iCity)
			if (iReason == SKIP_FITS or iReason == SKIP_NO_GOLD) and (iBest < 0 or iPrice < iBest):
				iBest = iPrice
		if iBest >= 0:
			return iBest
		return iBestAny

	# ---------------------------------------------------------------- add panel

	def getCities(self):
		lCities = []
		player = self.getPlayer()
		(pCity, iter) = player.firstCity(False)
		while pCity:
			lCities.append(pCity)
			(pCity, iter) = player.nextCity(iter, False)
		lCities.sort(lambda a, b: cmp(a.getName(), b.getName()))
		return lCities

	def isSchool(self, pCity):
		return pCity.getDominantBuilding(SpecialBuildingTypes.SPECIALBUILDING_EDUCATION) != -1

	def drawAddPanel(self):
		screen = self.getScreen()
		player = self.getPlayer()
		iX = self.RIGHT_X
		iW = self.RIGHT_W
		iY = self.TOP

		# target colony
		screen.setLabel("ExpertQueueAddLabel", "Background", localText.getText("TXT_KEY_EXPERT_QUEUE_ADD_FOR", ()), CvUtil.FONT_LEFT_JUSTIFY, iX, iY, 0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
		iY += 22
		screen.addDropDownBoxGFC(self.CITY_DROPDOWN, iX, iY, iW, WidgetTypes.WIDGET_GENERAL, -1, -1, FontTypes.GAME_FONT)
		screen.addPullDownString(self.CITY_DROPDOWN, localText.getText("TXT_KEY_EXPERT_QUEUE_NO_COLONY", ()), NO_COLONY, NO_COLONY, self.iCityID == NO_COLONY)
		for pCity in self.getCities():
			screen.addPullDownString(self.CITY_DROPDOWN, pCity.getName(), pCity.getID(), pCity.getID(), pCity.getID() == self.iCityID)
		iY += 36

		pCity = None
		if self.iCityID != NO_COLONY:
			pCity = player.getCity(self.iCityID)
			if pCity.isNone():
				pCity = None
				self.iCityID = NO_COLONY

		# school settings of the selected colony
		screen.hide(self.LEVEL_DROPDOWN)
		screen.hide(self.TRAVEL_DROPDOWN)
		screen.hide("ExpertQueueSchoolLabel")
		if pCity != None:
			if self.isSchool(pCity):
				screen.setLabel("ExpertQueueSchoolLabel", "Background", localText.getText("TXT_KEY_EXPERT_QUEUE_SCHOOL_SETTINGS", (pCity.getName(),)), CvUtil.FONT_LEFT_JUSTIFY, iX, iY, 0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
				iY += 22
				iHalf = (iW - 10) / 2
				screen.addDropDownBoxGFC(self.LEVEL_DROPDOWN, iX, iY, iHalf, WidgetTypes.WIDGET_GENERAL, -1, -1, FontTypes.GAME_FONT)
				iMinLevel = pCity.getExpertMinTeachLevel()
				screen.addPullDownString(self.LEVEL_DROPDOWN, localText.getText("TXT_KEY_EXPERT_QUEUE_MIN_LEVEL_ALL", ()), 0, 0, iMinLevel <= 1)
				for iLevel in range(2, player.getMaxTeachLevel() + 1):
					screen.addPullDownString(self.LEVEL_DROPDOWN, localText.getText("TXT_KEY_EXPERT_QUEUE_MIN_LEVEL", (iLevel,)), iLevel, iLevel, iMinLevel == iLevel)
				screen.addDropDownBoxGFC(self.TRAVEL_DROPDOWN, iX + iHalf + 10, iY, iHalf, WidgetTypes.WIDGET_GENERAL, -1, -1, FontTypes.GAME_FONT)
				iTurns = pCity.getExpertMaxTravelTurns()
				lOptions = list(TRAVEL_OPTIONS)
				if iTurns not in lOptions:
					lOptions.append(iTurns)
					lOptions.sort()
				for iOption in lOptions:
					if iOption < 0:
						szOption = localText.getText("TXT_KEY_EXPERT_QUEUE_DISTANCE_UNLIMITED", ())
					else:
						szOption = localText.getText("TXT_KEY_EXPERT_QUEUE_DISTANCE", (iOption,))
					screen.addPullDownString(self.TRAVEL_DROPDOWN, szOption, iOption, iOption, iOption == iTurns)
			else:
				screen.setLabel("ExpertQueueSchoolLabel", "Background", localText.getText("TXT_KEY_EXPERT_QUEUE_NOT_A_SCHOOL", (pCity.getName(),)), CvUtil.FONT_LEFT_JUSTIFY, iX, iY, 0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
				iY += 22
		iY += 36

		screen.setLabel("ExpertQueueAddHelp", "Background", localText.getText("TXT_KEY_EXPERT_QUEUE_ADD_HELP", ()), CvUtil.FONT_LEFT_JUSTIFY, iX, iY, 0, FontTypes.GAME_FONT, WidgetTypes.WIDGET_GENERAL, -1, -1)
		iY += 24

		screen.addTableControlGFC(self.ADD_TABLE, 2, iX, iY, iW, self.BOTTOM - iY, False, False, 32, 32, TableStyles.TABLE_STYLE_STANDARD)
		screen.setStyle(self.ADD_TABLE, "Table_StandardCiv_Style")
		screen.enableSelect(self.ADD_TABLE, True)
		screen.setTableColumnHeader(self.ADD_TABLE, 0, u"", iW * 55 / 100)
		screen.setTableColumnHeader(self.ADD_TABLE, 1, u"", iW * 45 / 100 - 10)

		self.lAddRows = []
		if pCity != None:
			self.fillCityJobs(pCity)
		self.fillFreeExperts(pCity)

	def addRow(self, iUnit, szText, szInfo, iKind, iData):
		screen = self.getScreen()
		iRow = len(self.lAddRows)
		screen.appendTableRow(self.ADD_TABLE)
		screen.setTableRowHeight(self.ADD_TABLE, iRow, 32)
		screen.setTableText(self.ADD_TABLE, 0, iRow, szText, gc.getUnitInfo(iUnit).getButton(), WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)
		screen.setTableText(self.ADD_TABLE, 1, iRow, szInfo, "", WidgetTypes.WIDGET_GENERAL, -1, -1, CvUtil.FONT_LEFT_JUSTIFY)
		self.lAddRows.append((iKind, iData))

	def fillCityJobs(self, pCity):
		# Jobs of this colony: every building job of its buildings, plus the field jobs worked right now.
		# Field jobs added here use "any field"; a specific field is requested in the colony screen.
		player = self.getPlayer()
		kCiv = gc.getCivilizationInfo(pCity.getCivilizationType())

		dWorked = {}
		dExperts = {}
		for i in range(pCity.getPopulation()):
			pUnit = pCity.getPopulationUnitByIndex(i)
			if pUnit.isNone():
				continue
			iProfession = pUnit.getProfession()
			if iProfession < 0:
				continue
			dWorked[iProfession] = dWorked.get(iProfession, 0) + 1
			if pUnit.getUnitType() == player.getExpertUnitForProfession(iProfession):
				dExperts[iProfession] = dExperts.get(iProfession, 0) + 1

		for iProfession in range(gc.getNumProfessionInfos()):
			kProfession = gc.getProfessionInfo(iProfession)
			if not kProfession.isCitizen() or not kCiv.isValidProfession(iProfession):
				continue
			iExpert = player.getExpertUnitForProfession(iProfession)
			if iExpert < 0:
				continue
			if kProfession.isWorkPlot():
				if dWorked.get(iProfession, 0) == 0 and player.countExpertQueueEntries(pCity.getID(), iProfession, -1) == 0:
					continue
			else:
				iSpecialBuilding = kProfession.getSpecialBuilding()
				if iSpecialBuilding < 0 or pCity.getDominantBuilding(iSpecialBuilding) == -1:
					continue

			szText = gc.getUnitInfo(iExpert).getDescription() + u" - " + kProfession.getDescription()
			szInfo = localText.getText("TXT_KEY_EXPERT_QUEUE_WORKED_BY", (dWorked.get(iProfession, 0), dExperts.get(iProfession, 0), player.countExpertQueueEntries(pCity.getID(), iProfession, -1)))
			self.addRow(iExpert, szText, szInfo, ROW_ADD_JOB, iProfession)

	def fillFreeExperts(self, pCity):
		# every teachable expert without a job (soldiers, pioneers, ...): it only walks to the colony,
		# or stays in its school colony if no colony is selected
		player = self.getPlayer()
		dQueued = {}
		if pCity != None:
			for i in range(player.getExpertQueueSize()):
				if player.getExpertQueueCity(i) == pCity.getID() and player.getExpertQueueProfession(i) < 0:
					iUnit = player.getExpertQueueUnit(i)
					dQueued[iUnit] = dQueued.get(iUnit, 0) + 1
		lUnits = []
		for iUnit in range(gc.getNumUnitInfos()):
			if player.isExpertQueueTeachable(iUnit):
				kUnit = gc.getUnitInfo(iUnit)
				lUnits.append((kUnit.NBMOD_GetTeachLevel(), kUnit.getDescription(), iUnit))
		lUnits.sort()
		for (iLevel, szName, iUnit) in lUnits:
			if pCity != None:
				szInfo = localText.getText("TXT_KEY_EXPERT_QUEUE_MOVE_ONLY", (dQueued.get(iUnit, 0),))
			else:
				szInfo = u"%d" % iLevel
			self.addRow(iUnit, szName, szInfo, ROW_ADD_FREE, iUnit)

	# ---------------------------------------------------------------- input

	def sendAction(self, eAction, iData1, iData2, iData3):
		CyMessageControl().sendPlayerAction(self.iPlayer, eAction, iData1, iData2, iData3)

	def handleInput(self, inputClass):
		screen = self.getScreen()
		szName = inputClass.getFunctionName()

		if inputClass.getNotifyCode() == NotifyCode.NOTIFY_LISTBOX_ITEM_SELECTED:
			if szName == self.CITY_DROPDOWN:
				iIndex = screen.getSelectedPullDownID(self.CITY_DROPDOWN)
				self.iCityID = screen.getPullDownData(self.CITY_DROPDOWN, iIndex)
				self.drawAddPanel()
				return 1
			if szName == self.LEVEL_DROPDOWN or szName == self.TRAVEL_DROPDOWN:
				self.sendSchoolSettings()
				return 1
			# tables report the clicked row in getMouseY (same as the trade route advisor)
			if szName == self.QUEUE_TABLE:
				iRow = inputClass.getMouseY()
				if iRow >= 0 and iRow < len(self.lQueueRows):
					if inputClass.getFlags() & MouseFlags.MOUSE_RBUTTONUP:
						# right-click removes the entry (the DLL widget does the same; removing an ID twice does nothing)
						self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_REMOVE, self.lQueueRows[iRow], -1, -1)
					else:
						self.iSelectedID = self.lQueueRows[iRow]
						self.drawQueue()
				return 1
			if szName == self.ADD_TABLE:
				iRow = inputClass.getMouseY()
				if iRow >= 0 and iRow < len(self.lAddRows):
					(iKind, iData) = self.lAddRows[iRow]
					if iKind == ROW_ADD_JOB and self.iCityID != NO_COLONY:
						self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_ADD, self.iCityID, iData, -1)
					elif iKind == ROW_ADD_FREE:
						self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_ADD_FREE, iData, self.iCityID, -1)
				return 1

		elif inputClass.getNotifyCode() == NotifyCode.NOTIFY_CHARACTER:
			# arrow keys move the selected entry, Delete removes it
			if self.iSelectedID >= 0:
				iKey = inputClass.getData()
				if iKey == int(InputTypes.KB_UP):
					self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_MOVE, self.iSelectedID, -1, -1)
					return 1
				if iKey == int(InputTypes.KB_DOWN):
					self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_MOVE, self.iSelectedID, 1, -1)
					return 1
				if iKey == int(InputTypes.KB_DELETE):
					self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_REMOVE, self.iSelectedID, -1, -1)
					return 1

		elif inputClass.getNotifyCode() == NotifyCode.NOTIFY_CLICKED:
			if inputClass.getButtonType() == WidgetTypes.WIDGET_GENERAL:
				iTag = inputClass.getData1()
				if iTag == BTN_CLEAR:
					self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_REMOVE, -1, -1, -1)
					return 1
				if self.iSelectedID >= 0:
					if iTag == BTN_TOP:
						self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_MOVE, self.iSelectedID, -MOVE_FAR, -1)
						return 1
					if iTag == BTN_UP:
						self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_MOVE, self.iSelectedID, -1, -1)
						return 1
					if iTag == BTN_DOWN:
						self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_MOVE, self.iSelectedID, 1, -1)
						return 1
					if iTag == BTN_BOTTOM:
						self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_MOVE, self.iSelectedID, MOVE_FAR, -1)
						return 1
					if iTag == BTN_REMOVE:
						self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_QUEUE_REMOVE, self.iSelectedID, -1, -1)
						return 1
		return 0

	def sendSchoolSettings(self):
		if self.iCityID == NO_COLONY:
			return
		screen = self.getScreen()
		pCity = self.getPlayer().getCity(self.iCityID)
		if pCity.isNone():
			return
		iMinLevel = pCity.getExpertMinTeachLevel()
		iTurns = pCity.getExpertMaxTravelTurns()
		iIndex = screen.getSelectedPullDownID(self.LEVEL_DROPDOWN)
		if iIndex >= 0:
			iMinLevel = screen.getPullDownData(self.LEVEL_DROPDOWN, iIndex)
		iIndex = screen.getSelectedPullDownID(self.TRAVEL_DROPDOWN)
		if iIndex >= 0:
			iTurns = screen.getPullDownData(self.TRAVEL_DROPDOWN, iIndex)
		self.sendAction(PlayerActionTypes.PLAYER_ACTION_EXPERT_SCHOOL_SETTINGS, self.iCityID, iMinLevel, iTurns)

	def update(self, fDelta):
		# redraw after our own network actions (or a graduation) changed the queue
		if self.iPlayer >= 0 and self.getScreen().isActive():
			if self.getPlayer().getExpertQueueRevision() != self.iRevision:
				self.drawContents()
		return 0

	def onClose(self):
		return 0
