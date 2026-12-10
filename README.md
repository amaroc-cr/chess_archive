# Designer Chess

A 3D chess board for playing with chess sets by famous designers and architects.

## Run
From `C:\Users\amaro\funn`:

```
python -m http.server 8741 --directory designer-chess
```
Then open http://localhost:8741. It loads three.js and chess.js from jsDelivr, so it needs internet.

## Playing online
Choose **Play a friend online** under Opponent. You play White and get a link; send it to your opponent, who plays Black when they open it. Moves go directly between the two browsers (WebRTC through [PeerJS](https://peerjs.com), using its free public connection server), so both of you need the page open at the same time. Each browser keeps the game in localStorage: if either of you reloads or drops out, reopen the same link and the game carries on. Undo is off in online games; New game and changing the set apply to both players.

## Sets
| Set | Designer | Source |
|---|---|---|
| Bauhaus (Model XVI) | Josef Hartwig, 1924 | Modelled from scratch in Blender. Wood: Poly Haven `oak_veneer_01` and `fine_grained_wood` (CC0) |
| Man Ray | Man Ray, 1920 | Modelled from scratch in Blender from `man-ray_ref1.jpg`: aluminium vs copper, glass-top board in a metal frame |
| Amorphous Organic | Alastair Mackie, 2003 | Modelled in Blender from `Mackie_ref0.webp`: amber cylinders with an insect inside each (`<piece>_inner` meshes), light-box board |
| Modern Chess Set | Rachel Whiteread, 2005 | Modelled in Blender from `whiteread_ref0-4.jpg` by `sets/whiteread/build_pieces.py` (runs headless: `blender -b --python build_pieces.py`): 32 individual pieces of doll's-house furniture (kitchen vs living room), vertex-coloured, with per-part gloss/chrome/fabric/wood; the board (`sets/whiteread/board.glb`) is modelled in Blender by `sets/whiteread/build_board.py` after the gallery photos `whiteread_ref3.jpg` and `whiteread_ref6.jpg`, square by square: `board.squares` in sets.json gives each square lino or carpet, its colours and pattern (the builder deepens and saturates them to match whiteread_ref1.jpg and whiteread_ref6.jpg); carpets take their pile and weave from Poly Haven scans (CC0: velour, polar fleece, curly teddy, jersey melange, hessian, corduroy, terry cloth, dirty carpet, floral jacquard, in `sets/textures/<id>/`, needed only to rebuild); folding mahogany tray with brass hinges; the furniture faces the opponent, as in the original |

Blender source for all sets: `sets/designer-chess.blend` (collections Bauhaus, ManRay, Mackie, Whiteread). Textures live in `sets/textures/`.

## Adding a set
1. Model six meshes named `pawn rook knight bishop queen king` (optionally plus `<name>_inner` meshes shown inside them, coloured by `materials.inner`). Or give every piece its own model, named by colour and start square (`w_e1`, `b_a7`, ...); the game keeps each piece's model as it moves. Use `{"vertexColors": true}` as the material to show colours painted in Blender; add `"vertexMaterial": true` to read a per-point `_mat` attribute (0 matt, 1 gloss, 2 chrome, 3 fabric, 4 wood; export with custom attributes on). Units: 1 = one board square. Put each origin at the bottom centre and have the piece face −Y in Blender. For the Pieces tab, `legendView: [x, y, z]` sets the camera direction (e.g. `[0, 3, 0.45]` looks down into see-through pieces) and `legendColumns: 3` lays the six out as a 3 × 2 grid. `faceOpponent: true` turns the pieces to face across the board rather than towards their own player.
2. Export them to `sets/<id>/pieces.glb` (glTF, Y-up, no materials needed).
3. Add an entry to `sets/sets.json` with its materials, board (thickness, border, light/dark/edge materials, optional frame) and any per-piece rotation.
