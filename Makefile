GRADLE := ./gradlew --console=plain
APK := app/build/outputs/apk/debug/app-debug.apk
RELEASE_APK := $(if $(BOOSTER_KEYSTORE),app/build/outputs/apk/release/app-release.apk,app/build/outputs/apk/release/app-release-unsigned.apk)
TESTPACK_APK := testpack/build/outputs/apk/debug/testpack-debug.apk
TESTPIN_APK := testpin/build/outputs/apk/debug/testpin-debug.apk
E2E := e2e
VERSION_NAME = $(shell awk -F'"' '/^[[:space:]]*versionName[[:space:]]*=/{print $$2; exit}' app/build.gradle.kts)

.PHONY: build release bump release-setup test test-e2e screenshots media precommit lint format clean clean-intermediates

build:
	$(GRADLE) :app:assembleDebug :testpack:assembleDebug :testpin:assembleDebug

# builds the release apk from app/build.gradle.kts version and packages dist/ + SHA256SUMS; BOOSTER_KEYSTORE and friends sign it
release:
	$(GRADLE) :app:assembleRelease
	mkdir -p dist
	rm -f dist/booster-*.apk dist/SHA256SUMS
	cp $(RELEASE_APK) dist/booster-v$(VERSION_NAME).apk
	cd dist && LC_ALL=C sha256sum booster-v$(VERSION_NAME).apk > SHA256SUMS

# file-only version bump (defaults to LEVEL=minor; supports LEVEL=patch|minor|major, VERSION=X.Y.Z, BUILD=M)
bump:
	python3 scripts/bump.py $(if $(LEVEL),--level $(LEVEL)) $(if $(VERSION),--version $(VERSION)) $(if $(BUILD),--build $(BUILD))

# boots (or reuses) this project's own emulator, installs both apks and runs the python suite
test-e2e: build
	BOOSTER_APK=$(APK) BOOSTER_TESTPACK_APK=$(TESTPACK_APK) BOOSTER_TESTPIN_APK=$(TESTPIN_APK) python3 -m unittest discover -s $(E2E) -t . -v

# one time: creates the release keystore (outside the repo) and stores the signing secrets on github
release-setup:
	sh scripts/release-setup.sh

# refreshes docs/screenshots from the real launcher on the project emulator
screenshots: build
	BOOSTER_APK=$(APK) python3 -m e2e.screenshots docs/screenshots

# composes deterministic docs/media/hero.png from docs/screenshots fixtures
media:
	python3 scripts/media.py

lint:
	$(GRADLE) :app:lintDebug
	ruff check $(E2E) scripts
	ruff format --check $(E2E) scripts

test:
	python3 -m unittest discover -s scripts -p 'test_*.py'

precommit: build lint test

format:
	ruff format $(E2E) scripts

clean-intermediates:
	rm -rf .gradle .kotlin .ruff_cache e2e/__pycache__ scripts/__pycache__ \
		app/build/intermediates app/build/tmp app/build/generated app/build/kotlin app/build/reports \
		testpack/build/intermediates testpack/build/tmp testpack/build/generated \
		testpin/build/intermediates testpin/build/tmp testpin/build/generated

clean:
	$(GRADLE) clean
	rm -rf dist .gradle .kotlin .ruff_cache e2e/__pycache__ scripts/__pycache__
