# Loading `.litematic` in Litematica & Pasting `.schem` in WorldEdit / FAWE

Every build exported with `proj.export_all(...)` produces both a native **`.litematic`** file and a **Sponge `.schem`** file.

---

## 1. Using `.litematic` in Litematica (`sakura-ryoko/litematica`)

1. Copy `<name>.litematic` into your Minecraft client's `schematics/` folder (`~/.minecraft/schematics/` or your launcher instance's `schematics/` directory).
2. Press **`M`** in-game → **Load Schematics** — you will immediately see the embedded `120×120` preview thumbnail, region count, dimensions, and total block count.
3. Click **Load Schematic** (with *Create placement* checked) and position it with the Stick tool or **Placement Configuration** (`M + P`).
4. **Survival Building:**
   - Open **Material List** (`M + L`) or pin the HUD to see exact stack and Shulker Box counts.
   - Enable **EasyPlace Mode** (`M + C` → Generic → `easyPlaceMode`) to place stairs, slabs, trapdoors, and directional blocks with exact orientation in 1 click.
   - Use **Render Layers** (`PageUp` / `PageDown` or `M` → Render Layers) to build floor-by-floor.
   - Run **Schematic Verifier** (`M + V`) at the end to verify `0` missing or wrong-state blocks.
5. **Creative Pasting in Litematica:**
   - Switch tool mode (`Ctrl + Scroll`) to **`Paste Schematic in world` (`5/9`)** while holding your Litematica tool item (Stick) and press **`executeOperation`**!

---

## 2. Pasting `.schem` on a Server with WorldEdit or FAWE

1. Copy `<name>.schem` into:
   - **FAWE:** `plugins/FastAsyncWorldEdit/schematics/`
   - **WorldEdit:** `plugins/WorldEdit/schematics/`
2. Stand at the desired **`(minX, minY, minZ)`** corner of the build (`Offset` is normalized to `[0, 0, 0]` so placement is 100% predictable!) and run:
   ```text
   //schem load <name>.schem
   //paste -a
   ```
   *(Include `-e` as `//paste -ae` if your build includes armor stands, paintings, or item frames!)*
3. Need Sponge Schematic v2 for an older 1.16–1.20 WorldEdit server? Convert in one command:
   ```bash
   python3 scripts/lit.py convert <name>.litematic <name>.v2.schem --schem-version 2 --mc-version 1.20.4
   ```
