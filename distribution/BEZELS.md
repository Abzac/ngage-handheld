# Install the optional N-Gage display frames

The main player includes the Neutral frame and the Edge Softness shader. Download [N-Gage-optional-branded-frames.zip](https://raw.githubusercontent.com/Abzac/ngage-catalog/main/bezels/N-Gage-optional-branded-frames.zip) if you want the Classic, QD Silver or QD Copper frame.

1. Complete **Initial N-Gage setup** on the SP. Shut it down, then open the TF-1 games partition on your computer. Its root contains the **N-Gage** and **Roms** folders.
2. Extract the custom-frame ZIP on your computer. Copy its **N-Gage** folder to the **root of that partition** and merge it with the existing **N-Gage** folder. To check the result, look for `N-Gage/appearance/QD-Silver.png` and `N-Gage/appearance/frames/QD-Silver.cfg` on TF-1.
3. Eject TF-1 safely and return it to the SP. Start an N-Gage game, press **M** to open RetroArch and go to **Settings → On-Screen Display → On-Screen Overlay → Overlay Preset**. In `N-Gage/appearance/frames/`, select **Classic.cfg**, **QD-Silver.cfg** or **QD-Copper.cfg**. Enable **Display Overlay** if it is off.

Select **Neutral.cfg** in the same folder to return to the frame supplied with the player. Neutral has no wordmark. Its 352 × 416 transparent opening fits the original 176 × 208 game image at 2× on the 640 × 480 screen. **Edge Softness** controls the game shader independently of the frame.
