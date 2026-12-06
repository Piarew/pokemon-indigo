# JSON files are run through jsonproc, which is a tool that converts JSON data to an output file
# based on an Inja template. https://github.com/pantor/inja

AUTO_GEN_TARGETS += include/constants/wild_encounter.h
include/constants/wild_encounter.h: $(DATA_SRC_SUBDIR)/wild_encounters.json $(DATA_SRC_SUBDIR)/wild_encounters.constants.json.txt
	$(JSONPROC) $^ $@

# Emerald carries Hoenn + Kanto + Johto. FireRed (and LeafGreen, which
# uses MAP_VERSION=firered) keeps the Sinnoh-era list. .map_version is a
# prerequisite so switching builds regenerates both outputs. It is not
# passed to jsonproc.
ifeq ($(MAP_VERSION),emerald)
REGION_MAP_SECTIONS_JSON := $(DATA_SRC_SUBDIR)/region_map/region_map_sections_emerald.json
REGION_MAP_SECTIONS_CONSTANTS := $(DATA_SRC_SUBDIR)/region_map/region_map_sections_emerald.constants.json.txt
else
REGION_MAP_SECTIONS_JSON := $(DATA_SRC_SUBDIR)/region_map/region_map_sections.json
REGION_MAP_SECTIONS_CONSTANTS := $(DATA_SRC_SUBDIR)/region_map/region_map_sections.constants.json.txt
endif
REGION_MAP_SECTIONS_ENTRIES := $(DATA_SRC_SUBDIR)/region_map/region_map_sections.json.txt

AUTO_GEN_TARGETS += $(DATA_SRC_SUBDIR)/region_map/region_map_entries.h
$(DATA_SRC_SUBDIR)/region_map/region_map_entries.h: $(REGION_MAP_SECTIONS_JSON) $(REGION_MAP_SECTIONS_ENTRIES) .map_version
	$(JSONPROC) $(REGION_MAP_SECTIONS_JSON) $(REGION_MAP_SECTIONS_ENTRIES) $@

$(C_BUILDDIR)/region_map.o: c_dep += $(DATA_SRC_SUBDIR)/region_map/region_map_entries.h

AUTO_GEN_TARGETS += include/constants/region_map_sections.h
include/constants/region_map_sections.h: $(REGION_MAP_SECTIONS_JSON) $(REGION_MAP_SECTIONS_CONSTANTS) .map_version
	$(JSONPROC) $(REGION_MAP_SECTIONS_JSON) $(REGION_MAP_SECTIONS_CONSTANTS) $@

AUTO_GEN_TARGETS += $(DATA_SRC_SUBDIR)/heal_locations.h
$(DATA_SRC_SUBDIR)/heal_locations.h: $(DATA_SRC_SUBDIR)/heal_locations.json $(DATA_SRC_SUBDIR)/heal_locations.json.txt
	$(JSONPROC) $^ $@

$(C_BUILDDIR)/heal_location.o: c_dep += $(DATA_SRC_SUBDIR)/heal_locations.h

AUTO_GEN_TARGETS += include/constants/heal_locations.h
include/constants/heal_locations.h: $(DATA_SRC_SUBDIR)/heal_locations.json $(DATA_SRC_SUBDIR)/heal_locations.constants.json.txt
	$(JSONPROC) $^ $@
