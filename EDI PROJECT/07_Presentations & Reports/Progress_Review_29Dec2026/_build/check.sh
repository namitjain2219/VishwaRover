# build, validate, render, contact sheets
cd "$(dirname "$0")"; W='C:\Users\saf\AppData\Local\Temp\claude\s\525580600713\scratchpad'
PYTHONDONTWRITEBYTECODE=1 python build.py || exit 1
PYTHONIOENCODING=utf-8 python ~/"Desktop/FY Btech/UHV/deck-build/_v/office/validate.py" ../Vishwa_Rover_Progress_Review.pptx | tail -12
powershell -NoProfile -ExecutionPolicy Bypass -File render.ps1 -Deck "$(cygpath -w "$PWD/../Vishwa_Rover_Progress_Review.pptx")" -Out "$W\\r"
cd "$(cygpath "$W")" && python sheet.py
