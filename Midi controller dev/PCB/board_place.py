import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "KiCad_Python"))

from Helpers import board_cut, place_bundle, place_circle


# --- Execution ---
if __name__ == "__main__":
    # Define board params
    KICAD_PAGE_OFFSET = 12.5 # mm
    PCB_SIZE_X = 151.0 # mm
    PCB_SIZE_Y = 70.0 # mm
    COLS = 4
    ROWS = 2

    # define led circle parameters
    LED_ROW = [1]
    LED_COL = [0, 1, 2, 3]
    LED_QUANTITY = 12
    RADIUS = 14.0  # mm

    # define bundle parameters
    BUNDLE_ROW = [1]
    BUNDLE_COL = [0, 1, 2, 3]
    
    #
    ECNODER_STANDOFF_RAD = 6.5
    
    #iterate over pcb grid placing leds in a circular pattern where we want
    led_index = 0
    row_index = 0
    for r in range(ROWS):
        col_index = 0
        for c in range(COLS):
            grid_dimensions = [(PCB_SIZE_X / COLS), (PCB_SIZE_Y / ROWS)]
            grid_coords = [grid_dimensions[0] * c + KICAD_PAGE_OFFSET, grid_dimensions[1] * r + KICAD_PAGE_OFFSET]
            grid_center = [grid_coords[0]+(grid_dimensions[0]/2), grid_coords[1]+(grid_dimensions[1]/2)]
            if c in LED_COL and r in LED_ROW:
                print(grid_center)
                place_circle(grid_center[0], grid_center[1], LED_QUANTITY, led_index, RADIUS)
                led_index += LED_QUANTITY
            if c in BUNDLE_COL and r in BUNDLE_ROW:
                print (col_index)
                print (row_index)
                place_bundle(center_x = grid_center[0]
                            ,center_y = grid_center[1]
                            ,centre_ref = f"U{3 + col_index}"
                            ,aux_refs = [[f"D{0 + col_index}", 0, 5.5]
                                        ,[f"L_FID_{0 + col_index}", -3.75, -2.5]
                                        ,[f"S{1 + (col_index * 4)}", ECNODER_STANDOFF_RAD, ECNODER_STANDOFF_RAD]
                                        ,[f"S{2 + (col_index * 4)}", -ECNODER_STANDOFF_RAD, ECNODER_STANDOFF_RAD]
                                        ,[f"S{3 + (col_index * 4)}", ECNODER_STANDOFF_RAD, -ECNODER_STANDOFF_RAD]
                                        ,[f"S{4 + (col_index * 4)}", -ECNODER_STANDOFF_RAD, -ECNODER_STANDOFF_RAD]                                                                                
                                        ]
                            )
            col_index += 1
        row_index += 1
        board_cut
        # Global Fiducials
        place_bundle(center_x = KICAD_PAGE_OFFSET + 5
                    ,center_y = PCB_SIZE_Y + KICAD_PAGE_OFFSET - 5
                    ,centre_ref = "G_FID_0"
                    )
        
        place_bundle(center_x = PCB_SIZE_X + KICAD_PAGE_OFFSET - 5
                    ,center_y = PCB_SIZE_Y + KICAD_PAGE_OFFSET - 5
                    ,centre_ref = "G_FID_1"
                    )

        place_bundle(center_x = PCB_SIZE_X + KICAD_PAGE_OFFSET - 5
                    ,center_y = KICAD_PAGE_OFFSET + 5
                    ,centre_ref = "G_FID_2"
                    )

        # Board Cut, defines the outline of the board but places a new cut everytime it is run, commenting out for now
        # board_cut(KICAD_PAGE_OFFSET, KICAD_PAGE_OFFSET, PCB_SIZE_X, PCB_SIZE_Y, 5)
            
            
