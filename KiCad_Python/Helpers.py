from queue import Empty
import glob
import math
import os

from kipy import KiCad
from kipy.board_types import BoardArc, BoardLayer, BoardSegment
from kipy.errors import ApiError
from kipy.errors import ConnectionError as KiCadConnectionError
from kipy.geometry import Angle, Vector2
from kipy.util.units import from_mm


def connect_board():
    # Honour an explicit socket, otherwise try every KiCad socket until one returns a board
    if os.environ.get("KICAD_API_SOCKET"):
        kicad = KiCad()
        return kicad, kicad.get_board()

    sockets = sorted(glob.glob("/tmp/kicad/api*.sock"), key=os.path.getmtime, reverse=True)
    for path in sockets:
        try:
            kicad = KiCad(socket_path=f"ipc://{path}", timeout_ms=1500)
            return kicad, kicad.get_board()
        except (ApiError, KiCadConnectionError):
            continue
    raise RuntimeError("No KiCad instance with an open PCB responded")

def place_circle(center_x, center_y, LED_QUANTITY, LED_STARTING_REF, RADIUS):
    # Connect to the running KiCad instance
    kicad, board = connect_board()
    
    # Open a modification batch
    commit = board.begin_commit()
    
    #get all footprints
    footprints = board.get_footprints()
    
    led_index = LED_STARTING_REF
    iter = 0
    DEGREES = 360 / math.tau
    for q in range(LED_QUANTITY):
        ref = f"LED{led_index}"
            
        for i in footprints:
            if i.reference_field.text.value == f"LED{led_index}":
                footprint = i
                break
            else:
                footprint = None
        
        if footprint:
            # Calculate x, y of led as an offset from centre, incrementing the angle with each iteration

            angle = -iter * (math.tau / LED_QUANTITY) + math.tau/4
            
            # CHANGE THE ANGLE NOT THIS FORMULA
            pos_x = center_x + RADIUS * math.cos(angle)
            pos_y = center_y - RADIUS * math.sin(angle)
            
            # Assign position using the correct Vector2 class
            footprint.position = Vector2.from_xy(from_mm(pos_x), y_nm=from_mm(pos_y))
            
            # Apply the rotation as a delta. Replacing the Angle object through
            # the IPC API can drop footprint data such as 3D model references.
            models = footprint.definition.models #for some reason setting orientation is deleting the model data so capture now and add back later

            target_degrees = angle * DEGREES
            footprint.orientation += Angle.from_degrees(
                target_degrees - footprint.orientation.degrees
            )
            
            #add back models
            if models:
                for i in models:
                    footprint.definition.add_item(i)
            
            board.update_items(footprint)
            iter += 1
            
        else:
            print(f"Warning: Footprint {ref} not found.")
            
        led_index += 1

    # Push all changes atomically to the layout
    board.push_commit(commit)

def place_bundle(center_x, center_y, centre_ref, aux_refs=None):
    # Connect to the running KiCad instance
    kicad, board = connect_board()
    
    # Open a modification batch
    commit = board.begin_commit()
    
    #get all footprints
    footprints = board.get_footprints()
    
    #find and place centre part
    for i in footprints:
        if i.reference_field.text.value == centre_ref:
            centre_footprint = i
            break
        else:
            centre_footprint = None
    print(i)
    if centre_footprint:
        centre_footprint.position = Vector2.from_xy(from_mm(center_x), y_nm=from_mm(center_y))
        board.update_items(centre_footprint)
    
    if aux_refs is not None:
    #find and place aux parts
        for i in aux_refs:
            for k in footprints:
                if k.reference_field.text.value == i[0]:
                    aux_footprint = k
                    break
                else:
                    aux_footprint = None

            if aux_footprint:
                print(i)
                aux_footprint.position = Vector2.from_xy(from_mm(center_x+i[1]), y_nm=from_mm(center_y+i[2]))  
                board.update_items(aux_footprint)

    # Push all changes atomically to the layout
    board.push_commit(commit)

def board_cut(x, y, width, height, rad, notches=()):
    """Draw a rounded-rectangle outline on Edge.Cuts (all values in mm).

    x, y: top-left corner. rad: corner radius.
    notches: iterable of (side, offset, notch_width, depth) where side is
    'top', 'right', 'bottom' or 'left', and offset is the distance of the notch
    centre along that edge, measured clockwise from the edge's start corner
    (top: from left, right: from top, bottom: from right, left: from bottom).
    """
    kicad, board = connect_board()
    commit = board.begin_commit()

    # (start corner, direction, inward normal, length) walking clockwise on screen
    edges = {
        "top":    ((x, y), (1, 0), (0, 1), width),
        "right":  ((x + width, y), (0, 1), (-1, 0), height),
        "bottom": ((x + width, y + height), (-1, 0), (0, -1), width),
        "left":   ((x, y + height), (0, -1), (1, 0), height),
    }
    order = list(edges)
    shapes = []

    def pt(origin, d, n, along, inset=0.0):
        return (origin[0] + d[0] * along + n[0] * inset,
                origin[1] + d[1] * along + n[1] * inset)

    def vec(p):
        return Vector2.from_xy(from_mm(p[0]), from_mm(p[1]))

    def line(a, b):
        seg = BoardSegment()
        seg.start, seg.end, seg.layer = vec(a), vec(b), BoardLayer.BL_Edge_Cuts
        shapes.append(seg)

    for idx, name in enumerate(order):
        origin, d, n, length = edges[name]
        cursor = rad
        side_notches = sorted((nt for nt in notches if nt[0] == name), key=lambda nt: nt[1])
        for _, offset, nw, depth in side_notches:
            a, b = offset - nw / 2, offset + nw / 2
            if a < cursor or b > length - rad:
                raise ValueError(f"Notch at {name} offset {offset} overlaps a corner or another notch")
            pts = [pt(origin, d, n, cursor), pt(origin, d, n, a), pt(origin, d, n, a, depth),
                   pt(origin, d, n, b, depth), pt(origin, d, n, b)]
            for p, q in zip(pts, pts[1:]):
                line(p, q)
            cursor = b
        line(pt(origin, d, n, cursor), pt(origin, d, n, length - rad))

        # corner arc into the next edge
        if rad > 0:
            nd = edges[order[(idx + 1) % 4]][1]
            corner = pt(origin, d, n, length)
            centre = (corner[0] - d[0] * rad + n[0] * rad, corner[1] - d[1] * rad + n[1] * rad)
            k = rad / math.sqrt(2)
            mid = (centre[0] + (d[0] - n[0]) * k, centre[1] + (d[1] - n[1]) * k)
            end = (corner[0] + nd[0] * rad, corner[1] + nd[1] * rad)
            arc = BoardArc()
            arc.start = vec(pt(origin, d, n, length - rad))
            arc.mid, arc.end, arc.layer = vec(mid), vec(end), BoardLayer.BL_Edge_Cuts
            shapes.append(arc)

    board.create_items(shapes)
    board.push_commit(commit)
