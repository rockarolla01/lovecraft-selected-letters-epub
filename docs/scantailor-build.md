# Building ScanTailor Advanced

ScanTailor Advanced prepares the scan photos for OCR (split spreads, deskew, de-warp; see
`docs/ocr-setup.md`, section 2). No fork publishes a current Windows build, so we build it ourselves.
Sources live outside this repo, in `C:\Projects\3rd-party\`.

| Folder | Repository | State |
|---|---|---|
| `scantailor-advanced-sup` | https://github.com/ScanTailor-Advanced/scantailor-advanced | v1.2.1 (May 2026), the maintained upstream; **build this one** |
| `vigri-scantailor-advanced` | https://github.com/vigri/scantailor-advanced | v1.1.1, merges upstream now and then; built in WSL 2026-11-30 (`build/scantailor`) |
| `scantailor-advanced` | https://github.com/4lex4/scantailor-advanced | original, last commit 2020 |
| `scantailor-libs-build` | https://github.com/4lex4/scantailor-libs-build | **not needed**: 2020 scripts that compile Qt, boost etc. from source (hours) |

The project's own CI builds only on Linux. Its README sends Windows users to `scantailor-libs-build`;
the routes below replace that with ready-made libraries.

## A. Native Windows build with MinGW (MSYS2)

MSYS2 provides the MinGW-w64 GCC toolchain **and** prebuilt Qt 6, boost, libtiff, libpng and
libjpeg-turbo, so only ScanTailor itself is compiled. (A bare mingw-w64 download such as
`mingw-w64-v11.0.0` is the runtime/headers *source* package, with no compiler: not usable here.)

Status: **works** (2026-12-01, v1.2.1, with the one-line patch below). Result:
`C:\Projects\3rd-party\scantailor-advanced-sup\build\scantailor-advanced.exe`, self-contained.

1. **Install MSYS2** from https://www.msys2.org into the default `C:\msys64`.
2. **Open the "MSYS2 UCRT64" shell** from the Start menu (not "MSYS2 MSYS": the packages below are
   the UCRT64 ones). Update, then install the toolchain and libraries:
   ```bash
   pacman -Syu        # if the window closes to finish the update, reopen UCRT64 and run it again
   pacman -S --needed mingw-w64-ucrt-x86_64-{toolchain,cmake,ninja,qt6-base,qt6-svg,qt6-tools,boost,libtiff,libpng,libjpeg-turbo,zlib}
   ```
   Qt 6 is used because CMakeLists tries Qt 6 first (components Core, Gui, Widgets, Xml, Network,
   LinguistTools, OpenGL, Svg, OpenGLWidgets, Test: all in `qt6-base`, `qt6-svg`, `qt6-tools`).
3. **Build**, in the same shell:
   ```bash
   cd /c/Projects/3rd-party/scantailor-advanced-sup
   cmake -G Ninja -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTS=OFF
   cmake --build build
   ```
   `-DBUILD_TESTS=OFF` skips the unit tests (and the need for boost's test library at run time).
   `PORTABLE_VERSION` is ON by default: settings are kept next to the exe where possible.
   Configure fails on v1.2.1 until the patch below is applied.
4. **Run** `./build/scantailor-advanced.exe` from the UCRT64 shell (Qt and the other DLLs are on its PATH).
5. **Start it by double-click** from Explorer: nothing extra to do. The build runs `windeployqt`,
   which puts all needed DLLs (Qt, MinGW runtime, tiff, png, jpeg, ICU, ...) and Qt plugins in
   `build\` (checked with `ldd`: every dependency resolves there). The warning
   `Cannot open .../qt6/translations/catalogs.json` only means Qt's own UI translations aren't
   copied; harmless. To move the program elsewhere, copy the whole `build\` folder, or only
   `scantailor-advanced.exe`, the `*.dll` files and the plugin subfolders (`platforms`, `styles`,
   `imageformats`, `iconengines`, `tls`, ...).

### Required patch: stale target name (v1.2.1)

Configure fails on Windows with `$<TARGET_FILE_DIR:scantailor>  No target "scantailor"` (three times).
The executable target was renamed to `scantailor-advanced` in 1.1.3 (upstream commit `54900dae`), but
the Windows-only `cmake/CopyToBuildDir.cmake` still names the old one; Linux CI never runs that file.
Fix, line 64 of `cmake/CopyToBuildDir.cmake` (applied to the local clone 2026-12-01):

```diff
-      COMMAND "${CMAKE_COMMAND}" "-DTARGET_DIR=$<TARGET_FILE_DIR:scantailor>"
+      COMMAND "${CMAKE_COMMAND}" "-DTARGET_DIR=$<TARGET_FILE_DIR:${target_name}>"
```

An upstream pull request with this fix exists; once it is merged, pull and drop the local patch
(`git checkout cmake/CopyToBuildDir.cmake`). The other configure messages (CMP0167, CMP0177, `cmake_minimum_required`
deprecation) are warnings only. The libraries from `C:\msys64\ucrt64` are found without the
`../libs` layout. The executable is `build/scantailor-advanced.exe`; the build runs `windeployqt`
on it automatically (Qt 6 on Windows).

## B. Linux build in WSL (known to work)

The same packages the project's CI uses; takes about 10 minutes. The program runs on the Windows
desktop through WSLg. Done this way for the vigri fork on 2026-11-30.

```bash
sudo apt install build-essential cmake qtbase5-dev libqt5svg5-dev qttools5-dev qttools5-dev-tools \
    libqt5opengl5-dev libboost-test-dev libboost-dev libjpeg-dev libpng-dev libtiff-dev zlib1g-dev
cd /mnt/c/Projects/3rd-party/scantailor-advanced-sup      # or vigri-scantailor-advanced
cmake -B build-wsl -DCMAKE_BUILD_TYPE=Release && cmake --build build-wsl -j
```

Start it from Windows: `wsl /mnt/c/Projects/3rd-party/scantailor-advanced-sup/build-wsl/scantailor`.
(The existing vigri build is in `vigri-scantailor-advanced/build/`.)
Reading images through `/mnt/c/...` is slower; for large batches copy them into the WSL home directory.

Don't build A and B into the same `build/` folder: use e.g. `build` for MSYS2 and `build-wsl` for WSL.

## C. Cross-compile from Linux (MXE)

The repo has `build-windows.sh` for this, but it first builds Qt and all libraries with MXE
(1–2 hours). Route A gives a native exe with less effort.
