# Brief 12: Never-seen photo bank

**Why:** only photos the engine has never seen can prove "any jewelry image".

**Build** `tools/photo_bank.py` and `analysis/proof_plan/photos/manifest.yaml`:
1. Sources that allow reuse only: museum open access (Metropolitan Museum, Cleveland, Smithsonian, Rijksmuseum), Wikimedia
   Commons, Openverse; CC0, public domain or CC BY with the credit kept. Respect each site's limits and robots rules, use a
   generic client name, put no personal details in requests. Skip any photo that shows a person's face.
2. Per photo: source page, licence, credit, SHA-256, kind of piece, difficulty (simple, complex, very complex), what makes
   it hard. Store links and hashes, never the image files. Drop near-duplicates, and anything already in the repo's releases
   or benchmark.
3. Like real customers' photos: modern fine jewelry first, plus phone photos, busy backgrounds, side views, pieces worn on a
   hand or neck, several pieces in one photo. Museum antiques alone are not enough; say how the mix looks.
4. Split by hash into rounds of 30 (5 of each kind) and one sealed proof set of 60 (10 of each kind). The sealed set's list is
   NOT committed and NOT shown to builders: only its size, its mix and the hash of the list. Send that list to the
   coordinator session only.
5. Also 15 photos that must be refused politely: no jewelry, too blurred, a drawing, a watch, a pile of pieces.

**Ends when** 3 rounds and the sealed set are full, every licence checked, every link opens.
