# Designer Chess

A 3D chess board for playing with chess sets by famous designers and architects.

## Run
From `C:\Users\amaro\funn`:

```
python -m http.server 8741 --directory designer-chess
```
Then open http://localhost:8741. It loads three.js and chess.js from jsDelivr, so it needs internet.

## Sets
| Set | Designer | Source |
|---|---|---|
| Bauhaus (Model XVI) | Josef Hartwig, 1924 | Modelled from scratch in Blender. Wood: Poly Haven `oak_veneer_01` and `fine_grained_wood` (CC0) |
| Man Ray | Man Ray, 1920 | Modelled from scratch in Blender from `man-ray_ref1.jpg`: aluminium vs copper, glass-top board in a metal frame |
| Amorphous Organic | Alastair Mackie, 2003 | Modelled in Blender from `Mackie_ref0.webp`: amber cylinders with an insect inside each (`<piece>_inner` meshes), light-box board |
| Modern Chess Set | Rachel Whiteread, 2005 | Modelled in Blender from `whiteread_ref0-2.jpg` by `sets/whiteread/build_pieces.py`: 32 individual pieces of doll's-house furniture (kitchen vs living room), vertex-coloured; procedural lino-and-carpet board |

Blender source for all sets: `sets/designer-chess.blend` (collections Bauhaus, ManRay, Mackie, Whiteread). Textures live in `sets/textures/`.

## Adding a set
1. Model six meshes named `pawn rook knight bishop queen king` (optionally plus `<name>_inner` meshes shown inside them, coloured by `materials.inner`). Or give every piece its own model, named by colour and start square (`w_e1`, `b_a7`, ...); the game keeps each piece's model as it moves. Use `{"vertexColors": true}` as the material to show colours painted in Blender. Units: 1 = one board square. Put each origin at the bottom centre and have the piece face −Y in Blender.
2. Export them to `sets/<id>/pieces.glb` (glTF, Y-up, no materials needed).
3. Add an entry to `sets/sets.json` with its materials, board (thickness, border, light/dark/edge materials, optional frame) and any per-piece rotation.
