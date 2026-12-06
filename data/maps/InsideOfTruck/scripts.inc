InsideOfTruck_MapScripts::
	map_script MAP_SCRIPT_ON_LOAD, InsideOfTruck_OnLoad
	map_script MAP_SCRIPT_ON_RESUME, InsideOfTruck_OnResume
	map_script MAP_SCRIPT_ON_FRAME_TABLE, InsideOfTruck_OnFrame
	.byte 0

InsideOfTruck_OnFrame:
	map_script_2 VAR_LITTLEROOT_INTRO_STATE, 0, InsideOfTruck_EventScript_Briefing
	.2byte 0

InsideOfTruck_OnLoad:
	setmetatile 4, 1, METATILE_InsideOfTruck_ExitLight_Top, FALSE
	setmetatile 4, 2, METATILE_InsideOfTruck_ExitLight_Mid, FALSE
	setmetatile 4, 3, METATILE_InsideOfTruck_ExitLight_Bottom, FALSE
	end

InsideOfTruck_OnResume:
	setstepcallback STEP_CB_TRUCK
	end

InsideOfTruck_EventScript_SetIntroFlags::
	lockall
	setflag FLAG_HIDE_MAP_NAME_POPUP
	checkplayergender
	goto_if_eq VAR_RESULT, MALE, InsideOfTruck_EventScript_SetIntroFlagsMale
	goto_if_eq VAR_RESULT, FEMALE, InsideOfTruck_EventScript_SetIntroFlagsFemale
	end

InsideOfTruck_EventScript_SetIntroFlagsMale::
	setrespawn HEAL_LOCATION_LITTLEROOT_TOWN_BRENDANS_HOUSE_2F
	setvar VAR_LITTLEROOT_INTRO_STATE, 1
	setflag FLAG_HIDE_LITTLEROOT_TOWN_MAYS_HOUSE_MOM
	setflag FLAG_HIDE_LITTLEROOT_TOWN_MAYS_HOUSE_TRUCK
	setflag FLAG_HIDE_LITTLEROOT_TOWN_BRENDANS_HOUSE_RIVAL_MOM
	setflag FLAG_HIDE_LITTLEROOT_TOWN_BRENDANS_HOUSE_RIVAL_SIBLING
	setflag FLAG_HIDE_LITTLEROOT_TOWN_BRENDANS_HOUSE_2F_POKE_BALL
	setvar VAR_LITTLEROOT_HOUSES_STATE_BRENDAN, 2
	setflag FLAG_HIDE_LITTLEROOT_TOWN_MAYS_HOUSE_2F_POKE_BALL
	setflag FLAG_HIDE_LITTLEROOT_TOWN_MAYS_HOUSE_MAY
	setflag FLAG_HIDE_LITTLEROOT_TOWN_MAYS_HOUSE_RIVAL_BEDROOM
	setdynamicwarp MAP_LITTLEROOT_TOWN, 3, 10
	releaseall
	end

InsideOfTruck_EventScript_SetIntroFlagsFemale::
	setrespawn HEAL_LOCATION_LITTLEROOT_TOWN_MAYS_HOUSE_2F
	setvar VAR_LITTLEROOT_INTRO_STATE, 2
	setflag FLAG_HIDE_LITTLEROOT_TOWN_BRENDANS_HOUSE_MOM
	setflag FLAG_HIDE_LITTLEROOT_TOWN_BRENDANS_HOUSE_TRUCK
	setflag FLAG_HIDE_LITTLEROOT_TOWN_MAYS_HOUSE_RIVAL_MOM
	setflag FLAG_HIDE_LITTLEROOT_TOWN_MAYS_HOUSE_RIVAL_SIBLING
	setflag FLAG_HIDE_LITTLEROOT_TOWN_MAYS_HOUSE_2F_POKE_BALL
	setvar VAR_LITTLEROOT_HOUSES_STATE_MAY, 2
	setflag FLAG_HIDE_LITTLEROOT_TOWN_BRENDANS_HOUSE_2F_POKE_BALL
	setflag FLAG_HIDE_LITTLEROOT_TOWN_BRENDANS_HOUSE_BRENDAN
	setflag FLAG_HIDE_LITTLEROOT_TOWN_BRENDANS_HOUSE_RIVAL_BEDROOM
	setdynamicwarp MAP_LITTLEROOT_TOWN, 12, 10
	releaseall
	end

InsideOfTruck_EventScript_MovingBox::
	msgbox InsideOfTruck_Text_BoxPrintedWithMonLogo, MSGBOX_SIGN
	end

InsideOfTruck_EventScript_Sergeant::
	lock
	faceplayer
	msgbox InsideOfTruck_Text_DoorsMove, MSGBOX_DEFAULT
	release
	end

InsideOfTruck_EventScript_Briefing::
	lockall
	turnobject LOCALID_PLAYER, DIR_NORTH
	applymovement LOCALID_TRUCK_SERGEANT, Common_Movement_FacePlayer
	waitmovement 0
	msgbox InsideOfTruck_Text_EyesUp, MSGBOX_DEFAULT
	msgbox InsideOfTruck_Text_BootsOnTheGround, MSGBOX_DEFAULT
	msgbox InsideOfTruck_Text_DevonIssueBalls, MSGBOX_DEFAULT
	msgbox InsideOfTruck_Text_DrawYourPartner, MSGBOX_DEFAULT
	closemessage
	setflag FLAG_SYS_POKEMON_GET
	special ChooseStarterNoBattle
	special HealPlayerParty
#if !IS_FRLG
	setmonmetlocation 0, MAPSEC_LITTLEROOT_TOWN
#endif
	msgbox InsideOfTruck_Text_GoodDraw, MSGBOX_DEFAULT
	msgbox InsideOfTruck_Text_StandardIssueBoots, MSGBOX_DEFAULT
	playfanfare MUS_OBTAIN_ITEM
	message InsideOfTruck_Text_ReceivedRunningShoes
	waitfanfare
	waitmessage
	setflag FLAG_RECEIVED_RUNNING_SHOES
	setflag FLAG_SYS_B_DASH
	msgbox InsideOfTruck_Text_SynchronizeWatches, MSGBOX_DEFAULT
	closemessage
	fadescreen FADE_TO_BLACK
	special StartWallClock
	delay 30
	setflag FLAG_SET_WALL_CLOCK
	setflag FLAG_HIDE_LITTLEROOT_TOWN_PLAYERS_HOUSE_VIGOROTH_1
	setflag FLAG_HIDE_LITTLEROOT_TOWN_PLAYERS_HOUSE_VIGOROTH_2
	msgbox InsideOfTruck_Text_DoorsInThree, MSGBOX_DEFAULT
	closemessage
	playse SE_TRUCK_STOP
	waitse
	playse SE_TRUCK_UNLOAD
	waitse
	setvar VAR_0x8004, 1
	setvar VAR_0x8005, 1
	setvar VAR_0x8006, 6
	setvar VAR_0x8007, 2
	special ShakeCamera
	waitstate
	playse SE_TRUCK_DOOR
	waitse
	msgbox InsideOfTruck_Text_DoorsMove, MSGBOX_DEFAULT
	setflag FLAG_RESCUED_BIRCH
	setflag FLAG_HIDE_ROUTE_101_BIRCH_ZIGZAGOON_BATTLE
	setflag FLAG_HIDE_ROUTE_101_BIRCH_STARTERS_BAG
	setflag FLAG_MET_RIVAL_MOM
	clearflag FLAG_HIDE_LITTLEROOT_TOWN_BIRCHS_LAB_BIRCH
	clearflag FLAG_HIDE_LITTLEROOT_TOWN_BIRCHS_LAB_UNKNOWN_0x380
	clearflag FLAG_HIDE_ROUTE_101_BOY
	setvar VAR_BIRCH_LAB_STATE, 3
	setvar VAR_ROUTE101_STATE, 3
	setvar VAR_LITTLEROOT_RIVAL_STATE, 3
	setvar VAR_LITTLEROOT_TOWN_STATE, 2
	goto InsideOfTruck_EventScript_SetIntroFlags
	end

InsideOfTruck_Text_EyesUp:
	.string "Eyes up, {PLAYER}. Drop point is\n"
	.string "Littleroot Town. Two minutes out.$"

InsideOfTruck_Text_BootsOnTheGround:
	.string "Command wants boots on the ground\n"
	.string "before dark. Devon packed your kit.$"

InsideOfTruck_Text_DevonIssueBalls:
	.string "Three Devon-issue balls, factory\n"
	.string "sealed. Whatever you draw obeys.$"

InsideOfTruck_Text_DrawYourPartner:
	.string "Draw your partner. Make it count.$"

InsideOfTruck_Text_GoodDraw:
	.string "Good draw. The seal holds, so it\n"
	.string "follows every order you give.$"

InsideOfTruck_Text_StandardIssueBoots:
	.string "Standard-issue boots. When the\n"
	.string "order is move, you run.$"

InsideOfTruck_Text_ReceivedRunningShoes:
	.string "{PLAYER} received Running Shoes!$"

InsideOfTruck_Text_SynchronizeWatches:
	.string "Synchronize watches. Set the hour,\n"
	.string "then stand by the doors.$"

InsideOfTruck_Text_DoorsInThree:
	.string "Clock's good. Doors in three...\n"
	.string "two...$"

InsideOfTruck_Text_DoorsMove:
	.string "Doors! Move, move, move!$"

InsideOfTruck_Text_BoxPrintedWithMonLogo:
	.string "Devon supply crate. Stenciled:\n"
	.string "PROPERTY OF HOENN COMMAND.$"

