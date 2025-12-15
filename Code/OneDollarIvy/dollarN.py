"""
ndollar.py
Implementation of the $N Multistroke Recognizer (Python).
Based on the pseudo-code in the user's ndollar.pdf. :contentReference[oaicite:1]{index=1}

Defaults taken from the paper:
  N = 96            # number of resampled points
  SIZE = 250        # reference square size
  DELTA = 0.30      # dimensional-sensitivity threshold
  O = (0,0)         # translate-to origin
  I = 12            # index for start unit vector
  PHI_ANGLE = 30°   # start angle threshold for matching (in radians below)
  THETA = 45°       # rotation range for search
  THETA_DELTA = 2°  # search resolution
"""

from math import hypot, atan2, cos, sin, sqrt, acos, pi
from itertools import permutations
import copy

# --------------------------
# Data structures & helpers
# --------------------------

class Point:
    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
    def __repr__(self):
        return f"Point({self.x:.2f},{self.y:.2f})"

def distance(a: Point, b: Point):
    return hypot(a.x - b.x, a.y - b.y)

def path_length(points):
    if len(points) < 2: return 0.0
    d = 0.0
    for i in range(1, len(points)):
        d += distance(points[i-1], points[i])
    return d

def centroid(points):
    if not points:
        return Point(0,0)
    sx = sum(p.x for p in points)
    sy = sum(p.y for p in points)
    n = len(points)
    return Point(sx/n, sy/n)

# clamp for numeric safety in acos
def clamp(v, lo=-1.0, hi=1.0):
    return max(lo, min(hi, v))

# --------------------------
# Core preprocessing steps
# --------------------------

def resample(points, n):
    """RESAMPLE(points, n)"""
    if len(points) == 0:
        return []
    I = path_length(points) / (n - 1)
    D = 0.0
    newPoints = [Point(points[0].x, points[0].y)]
    pts = [Point(p.x, p.y) for p in points]  # local copy to insert
    i = 1
    while i < len(pts):
        d = distance(pts[i-1], pts[i])
        if (D + d) >= I and d > 0.0:
            t = (I - D) / d
            qx = pts[i-1].x + t * (pts[i].x - pts[i-1].x)
            qy = pts[i-1].y + t * (pts[i].y - pts[i-1].y)
            q = Point(qx, qy)
            newPoints.append(q)
            pts.insert(i, q)  # q becomes the next point in loop
            D = 0.0
            i += 1
        else:
            D += d
            i += 1
    # sometimes numerical issues: ensure we have exactly n points
    if len(newPoints) < n:
        newPoints.append(Point(points[-1].x, points[-1].y))
    # if more (rare), trim
    if len(newPoints) > n:
        newPoints = newPoints[:n]
    return newPoints

def indicative_angle(points):
    """INDICATIVE-ANGLE(points) => atan2(cy - p0.y, cx - p0.x)"""
    c = centroid(points)
    return atan2(c.y - points[0].y, c.x - points[0].x)

def rotate_by(points, omega):
    """ROTATE-BY(points, omega) around centroid"""
    c = centroid(points)
    cosA = cos(omega)
    sinA = sin(omega)
    newPoints = []
    for p in points:
        qx = (p.x - c.x) * cosA - (p.y - c.y) * sinA + c.x
        qy = (p.x - c.x) * sinA + (p.y - c.y) * cosA + c.y
        newPoints.append(Point(qx, qy))
    return newPoints

def bounding_box(points):
    if not points:
        return (0,0,0,0)
    minx = min(p.x for p in points)
    maxx = max(p.x for p in points)
    miny = min(p.y for p in points)
    maxy = max(p.y for p in points)
    return (minx, miny, maxx-minx, maxy-miny)

def scale_dim_to(points, size, delta):
    """
    SCALE-DIM-TO(points, size, ∂)
    If min(width/height, height/width) ≤ ∂ then treat as nearly square => uniform scaling
    Else scale independently in x and y.
    Note: keep origin at (0,0) relative — actual translation is performed later.
    """
    minx, miny, w, h = bounding_box(points)
    newPoints = []
    # shift to origin before scaling for stability (but we will center later)
    for p in points:
        # compute q relative to box origin (minx, miny)
        rx = p.x - minx
        ry = p.y - miny
        if w == 0 or h == 0:
            # degenerate: just scale by size
            qx = rx
            qy = ry
        else:
            if min(w/h, h/w) <= delta:
                # uniform scale by max side
                scale = size / max(w, h)
                qx = rx * scale
                qy = ry * scale
            else:
                qx = rx * (size / w)
                qy = ry * (size / h)
        newPoints.append(Point(qx, qy))
    return newPoints

def translate_to(points, k):
    """TRANSLATE-TO(points, k) where k is a Point or tuple (kx, ky) and moves centroid to k"""
    kx, ky = (k.x, k.y) if isinstance(k, Point) else (k[0], k[1])
    c = centroid(points)
    newPoints = []
    for p in points:
        qx = p.x + kx - c.x
        qy = p.y + ky - c.y
        newPoints.append(Point(qx, qy))
    return newPoints

def calc_start_unit_vector(points, I):
    """CALC-START-UNIT-VECTOR(points, I) using index I (points[I] - points[0])"""
    if len(points) <= I:
        I = min(len(points)-1, I)
    qx = points[I].x - points[0].x
    qy = points[I].y - points[0].y
    denom = sqrt(qx*qx + qy*qy)
    if denom == 0:
        return (1.0, 0.0)
    return (qx/denom, qy/denom)

def angle_between_vectors(a, b):
    """ANGLE-BETWEEN-VECTORS(A,B) in radians"""
    (ax, ay) = a
    (bx, by) = b
    dot = ax*bx + ay*by
    dot = clamp(dot, -1.0, 1.0)
    return acos(dot)

# --------------------------
# Multistroke & unistroke generation
# --------------------------

def heap_permute(n, order, out):
    """
    HEAP-PERMUTE implementation (recursive) - appends permutations of 'order' into out.
    'order' is a list.
    """
    if n == 1:
        out.append(order.copy())
    else:
        for i in range(n):
            heap_permute(n-1, order, out)
            if n % 2 == 1:
                # swap order[0], order[n-1]
                order[0], order[n-1] = order[n-1], order[0]
            else:
                order[i], order[n-1] = order[n-1], order[i]

def generate_unistroke_permutations(strokes):
    """
    GENERATE-UNISTROKE-PERMUTATIONS(strokes)
    returns list of unistrokes, where each unistroke is a list of Points built by combining strokes
    according to all permutations and all bit-flip combinations.
    Each stroke is a list of Points.
    """
    k = len(strokes)
    order = list(range(k))
    orders = []
    heap_permute(k, order, orders)  # fills orders with permutations
    unistrokes = []
    for R in orders:
        # for b from 0 to 2^|R| - 1  (every combination of reversing strokes)
        for b in range(0, 2**len(R)):
            unistroke = []
            for i, idx in enumerate(R):
                stroke = strokes[idx]
                # bit at position i (LSB = position 0)
                if ((b >> i) & 1) == 1:
                    pts = list(reversed(stroke))
                else:
                    pts = stroke
                # append stroke points to unistroke
                for p in pts:
                    unistroke.append(Point(p.x, p.y))
            unistrokes.append(unistroke)
    return unistrokes

def combine_strokes(strokes):
    """COMBINE-STROKES(strokes) - flatten list of strokes into point list"""
    pts = []
    for s in strokes:
        for p in s:
            pts.append(Point(p.x, p.y))
    return pts

# --------------------------
# Matching: distance at best angle
# --------------------------

def path_distance(A, B):
    """PATH-DISTANCE(A,B) = average point-to-point distance (assumes same length)"""
    if not A or not B:
        return float('inf')
    d = 0.0
    n = min(len(A), len(B))
    for i in range(n):
        d += distance(A[i], B[i])
    return d / n

# DISTANCE-AT-ANGLE(points, T, theta)
def distance_at_angle(points, Tpoints, theta):
    newPoints = rotate_by(points, theta)
    return path_distance(newPoints, Tpoints)

# DISTANCE-AT-BEST-ANGLE(points, T, theta_a, theta_b, theta_delta)
def distance_at_best_angle(points, Tpoints, theta_a, theta_b, theta_delta):
    phi = 0.5 * (-1.0 + sqrt(5.0))  # golden ratio factor
    x1 = phi * theta_a + (1 - phi) * theta_b
    f1 = distance_at_angle(points, Tpoints, x1)
    x2 = (1 - phi) * theta_a + phi * theta_b
    f2 = distance_at_angle(points, Tpoints, x2)
    while abs(theta_b - theta_a) > theta_delta:
        if f1 < f2:
            theta_b = x2
            x2 = x1
            f2 = f1
            x1 = phi * theta_a + (1 - phi) * theta_b
            f1 = distance_at_angle(points, Tpoints, x1)
        else:
            theta_a = x1
            x1 = x2
            f1 = f2
            x2 = (1 - phi) * theta_a + phi * theta_b
            f2 = distance_at_angle(points, Tpoints, x2)
    return min(f1, f2)

# --------------------------
# Recognizer classes
# --------------------------

class Unistroke:
    """Hold a preprocessed unistroke variant for a template (precomputed)."""
    def __init__(self, points, start_vector):
        self.points = points  # list of Points (preprocessed resampled, scaled, translated)
        self.start_vector = start_vector  # (vx, vy)

class MultistrokeTemplate:
    """A template consisting of original strokes and all its generated unistrokes (preprocessed)."""
    def __init__(self, name, strokes_raw):
        self.name = name
        self.strokes_raw = strokes_raw  # list of strokes: each stroke = list of Points
        self.unistrokes = []  # list of Unistroke objects (preprocessed)
    def add_unistroke(self, unistroke: Unistroke):
        self.unistrokes.append(unistroke)

class NRecognizer:
    def __init__(self, N=96, size=250, delta=0.30, origin=(0,0), I=12,
                 phi_angle_deg=30.0, theta_deg=45.0, theta_delta_deg=2.0, require_same_strokes=False):
        self.N = N
        self.size = size
        self.delta = delta
        self.origin = origin
        self.I = I
        self.phi_angle = phi_angle_deg * pi / 180.0
        self.theta = theta_deg * pi / 180.0
        self.theta_delta = theta_delta_deg * pi / 180.0
        self.templates = []  # list of MultistrokeTemplate
        self.require_same_strokes = require_same_strokes

    # Add a template: strokes_raw is list of strokes, each stroke is list of (x,y) or Point
    def add_template(self, name, strokes_raw):
        # normalize stroke inputs to Points
        strokes = []
        for s in strokes_raw:
            pts = [p if isinstance(p, Point) else Point(p[0], p[1]) for p in s]
            strokes.append(pts)
        mt = MultistrokeTemplate(name, strokes)
        # Step 1: generate unistroke permutations from template strokes
        unistrokes_raw = generate_unistroke_permutations(strokes)
        for Upoints in unistrokes_raw:
            # Steps 3..6 for templates (preprocessing)
            Upoints = resample(Upoints, self.N)
            omega = indicative_angle(Upoints)
            Upoints = rotate_by(Upoints, -omega)
            Upoints = scale_dim_to(Upoints, self.size, self.delta)
            # if using bounded rotation invariance, restore orientation by +omega
            # the pseudo-code performs CHECK-RESTORE-ORIENTATION(Upoints, +omega)
            # but the effect in templates is to restore orientation (paper suggests this)
            Upoints = rotate_by(Upoints, +omega)
            Upoints = translate_to(Upoints, self.origin)
            Uvector = calc_start_unit_vector(Upoints, self.I)
            mt.add_unistroke(Unistroke(Upoints, Uvector))
        self.templates.append(mt)
        return mt

    # Recognize a candidate: strokes_candidate is list of strokes, each stroke list of (x,y) or Point
    def recognize(self, strokes_candidate):
        # Normalize
        strokes = []
        for s in strokes_candidate:
            pts = [p if isinstance(p, Point) else Point(p[0], p[1]) for p in s]
            strokes.append(pts)

        # Steps for candidate: combine strokes into one point list (Step 2)
        candidate_points = combine_strokes(strokes)
        # Steps 3..6 on candidate
        candidate_points = resample(candidate_points, self.N)
        omega = indicative_angle(candidate_points)
        candidate_points = rotate_by(candidate_points, -omega)
        candidate_points = scale_dim_to(candidate_points, self.size, self.delta)
        # If using bounded rotation invariance then restore drawn orientation by rotating +omega
        candidate_points = rotate_by(candidate_points, +omega)
        candidate_points = translate_to(candidate_points, self.origin)
        v = calc_start_unit_vector(candidate_points, self.I)  # start unit vector

        best_distance = float('inf')
        best_template = None

        # Step 7: Match candidate points (with start vector v) to templates
        for M in self.templates:
            if self.require_same_strokes and (len(M.strokes_raw) != len(strokes)):
                continue
            for U in M.unistrokes:
                # angle between v and U.start_vector
                ang = angle_between_vectors(v, U.start_vector)
                if ang <= self.phi_angle:
                    d = distance_at_best_angle(candidate_points, U.points, -self.theta, self.theta, self.theta_delta)
                    if d < best_distance:
                        best_distance = d
                        best_template = M

        if best_template is None:
            return (None, 0.0)  # no match

        # convert distance to score: score = 1 - b / [0.5 * sqrt(size^2 + size^2)]
        denom = 0.5 * sqrt(self.size*self.size + self.size*self.size)
        score = 1.0 - (best_distance / denom)
        # clamp score 0..1
        if score < 0: score = 0.0
        if score > 1: score = 1.0
        return (best_template.name, score)

# --------------------------
# Example usage
# --------------------------
if __name__ == "__main__":
    # Simple demo: create recognizer, add a triangle template, try to recognize a candidate triangle
    recognizer = NRecognizer()

    # Define a template: triangle as 3 strokes (here one stroke for simplicity)
    triangle_template = [
        [(30, 7), (103, 7), (67, 87), (30, 7)]  # a closed triangle stroke
    ]
    recognizer.add_template("triangle", triangle_template)

    # Candidate: roughly same triangle drawn by user (one stroke)
    candidate = [
        [(32, 10), (100, 12), (70, 82), (34, 12)]
    ]

    name, score = recognizer.recognize(candidate)
    print("Recognized:", name, "score:", score)

    # Example with multistroke template: 'V' composed of two strokes
    v_template = [
        [(0,0),(50,100)],  # stroke 1
        [(100,0),(50,100)] # stroke 2
    ]
    recognizer.add_template("V_multistroke", v_template)

    # Candidate drawing: two strokes for V
    candidate_v = [
        [(1,1),(49,99)],
        [(99,1),(51,101)],
    ]
    name2, score2 = recognizer.recognize(candidate_v)
    print("Recognized:", name2, "score:", score2)
