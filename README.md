# Vertex Group Merger
## Overview
This is a Blender addon for merging multiple vertex groups into a single target group. Weights can be merged using additive or subtractive methods, and there are options to adjust the total weight and preserve source groups.  
You can quickly merge vertex groups without having to set up multiple Vertex Weight Mix modifiers.

## Features
- **Additive Mode**: Add weights from source groups to the target group
- **Subtractive Mode**: Subtract weights from source groups from the target group
- **Weight Control**: Option to maintain total weight ≤ 1.0
- **Group Preservation**: Option to keep source groups after merging
- **Range Selection**: Shift+Click to select multiple vertex groups at once
- **Search**: Filter the source group list by name
- **Select All / Clear All**: Header checkbox to select all shown groups or clear all selections

## How to Use
1. Select a mesh object with vertex groups
2. Open the "Edit" tab in the 3D View side panel (press N to display)
3. Select the target vertex group in "Target Group"
4. Choose the operation mode (Add or Subtract) using the radio buttons
5. Select the source vertex groups from the list
6. Set the "Maintain Total Weight ≤ 1.0" option if needed
7. Set the "Keep Source Groups" option if you want to preserve the source groups
8. Click the "Merge Selected Groups" button

## Operation Modes
- **Add**: Source group weights are added to the target group weights (default behavior)
- **Subtract**: Source group weights are subtracted from the target group weights
  - Vertices with resulting zero weight will be automatically removed from the target group

## Options
- **Maintain Total Weight ≤ 1.0**: Ensures the final vertex weights don't exceed 1.0
- **Keep Source Groups**: Preserves source groups after the merge operation (they won't be deleted)

## Range Selection (Shift+Click)
Hold Shift while clicking a checkbox to select multiple vertex groups at once.

### How to Use
1. **Select Start Point**: Click the checkbox of the first vertex group in your desired range
2. **Select End Point**: Hold Shift and click the checkbox of the last vertex group in your desired range
3. **Result**: All vertex groups between the start and end points will be set to the same state (ON/OFF) as the Shift+clicked checkbox

The range always starts from the last clicked checkbox, so you can keep extending the selection with further Shift+Clicks.

You can also drag across checkboxes to toggle several vertex groups at once.

### Examples
- **To turn ON a range**: Click Group_01 (OFF→ON), then Shift+Click Group_05 (OFF→ON). Result: Group_01 through Group_05 will all be turned ON
- **To turn OFF a range**: Click Group_03 (ON→OFF), then Shift+Click Group_07 (ON→OFF). Result: Group_03 through Group_07 will all be turned OFF

## Search
Type in the search field above the source groups list to show only the vertex groups whose names contain the text (case-insensitive).

- Shift+Click range selection only affects the groups currently shown in the list
- Groups that are checked stay checked even when hidden by the search, and they are merged too. The number of selected groups is shown at the top right of the list

## Select All / Clear All
The checkbox at the left of the "Select Source Groups" header works like the one in a mail client:

- **When nothing is selected**: Selects all vertex groups shown in the list (only the matching ones while searching)
- **When any group is selected**: Clears all selections, including groups hidden by the search

## Requirements
Blender 4.2.0 or higher

> **Note:** For Blender 3.6–4.1, please use [v0.5.0](https://github.com/kxn4t/vertex-group-merger/releases/tag/v0.5.0) (final legacy version).

## Installation
1. Open Blender's "Edit" → "Preferences" → "Get Extensions"
2. Open "Repositories" → click "+" → "Add Remote Repository"
3. Enter the URL: `https://kxn4t.github.io/blender-extensions/index.json`
4. Search for "Vertex Group Merger" and install

## License
GPL v3 License (see LICENSE). Free for both personal and commercial use.