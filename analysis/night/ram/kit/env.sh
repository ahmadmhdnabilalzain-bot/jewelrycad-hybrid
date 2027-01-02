# . analysis/night/ram/kit/env.sh [WORK FOLDER, 15 GB free, outside git]   from the repository's root; then every script here runs from analysis/opus_sculptor_ram
export ROOT=$(git rev-parse --show-toplevel); export S=${1:-/tmp/ram}; export PHOTOS=$S/photos CACHE=$S/cache KIT=$ROOT/analysis/night/ram/kit PY=${PY:-$ROOT/.venv/bin/python}
export PYTHONPATH=$ROOT/engine:$ROOT/analysis/opus_sculptor_ram
mkdir -p $PHOTOS $CACHE $S/out; [ -f $CACHE/cap.npz ] || cp $KIT/cap.npz $CACHE/
while read sum f; do        # the museum's own four files, public domain, never in git
  [ -f $PHOTOS/$f.jpg ] || curl -sfL -o $PHOTOS/$f.jpg https://images.metmuseum.org/CRDImages/eg/original/$f.jpg
  echo "$sum  $PHOTOS/$f.jpg" | sha256sum -c -
done <<'P'
75b4b287017fb0e8a43c05c1994b0728167b1d1b99fab1590234a25c9f46884e 1989.281.98_front
37e9c49245c1653b07cba6eae05bda89affc95ddf95e6e2ddbd8cfd38d2168c6 1989.281.98_lp
48bf84d2b59190cecd804ca7e9df937418d8de5a3ac641c247af9d92897574b0 1989.281.98_rp
9a3ebbe90e0aa25f47de5851d49538ef61a2ed3a1e2052ca74d31dc79533ce9d DP139144
P
cd $ROOT/analysis/opus_sculptor_ram
