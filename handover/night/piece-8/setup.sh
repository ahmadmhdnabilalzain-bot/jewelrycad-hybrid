# Puts the helpers, the photos and the wall reader in /tmp/piece8, where the scripts look for them. Run from the repository root.
set -e
S=/tmp/piece8; R=repos/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/releases/assets
mkdir -p $S/photos; cp handover/night/piece-8/*.py handover/night/piece-8/*.sh $S/
gh api -H "Accept: application/octet-stream" $R/660526232 > $S/photos/scrollband.input.png
gh api -H "Accept: application/octet-stream" $R/660462180 > $S/photos/ring008.input.png
curl -sSf -o $S/photos/r3.jpg https://openaccess-cdn.clevelandart.org/1920.251/1920.251_web.jpg
curl -sSf -o $S/photos/r3big.jpg https://openaccess-cdn.clevelandart.org/1920.251/1920.251_print.jpg
cp engine/castability.py $S/castability_nc.py      # the wall rule is in the branch's own reader now
sha256sum $S/photos/* | cut -c1-12,65-
