'Convert between a geometric Z parameter and circular curvature.'
import numpy as np

def circle_from_Z(L, Z):
    'Return circle radius and 100/radius from length L and Z using the implemented three-point plan geometry. Inputs may be arrays.'

    ''' # Points profile
    A = (0.0, 0.0)
    #B = (L/2, (Z*L/2) - (Z*L/4))
    B = (L / 2.0, (Z * L / 2.0) + (Z * L / 4.0))
    C = (L, Z * L)'''
    
    # Points plan
    A = (0.0, 0.0)
    #B = (L/2, (Z*L/2) - (Z*L/4))
    B = (L / 2.0, (Z * L / 2.0) + (Z * L / 4.0))
    C = (L, 0)

    # distance between two points
    def distance(p1, p2):
        return np.hypot(p2[0] - p1[0], p2[1] - p1[1])

    # Side lengths
    AB = distance(A, B)
    BC = distance(B, C)
    AC = distance(A, C)

    # Semi-perimeter
    s = (AB + BC + AC) / 2

    # Area (Heron's formula)
    area = np.sqrt(s * (s - AB) * (s - BC) * (s - AC))

    # radius
    radius = (AB * BC * AC) / (4 * area)

    # Curve (here scaled by 100 as in method)
    curve = 100 / radius

    return radius, curve

def Z_from_circle(L, curve, Z0):
    'Attempt to solve for Z from length and curvature. This function calls np.fsolve, which is not available in NumPy; it is unverified and is not called by the supplied package modules.'

    def distance(p1, p2):
        return np.hypot(p2[0] - p1[0], p2[1] - p1[1])

    def curve_from_Z(Z):
        
        '''# Points profile
        A = (0, 0)
        #B = (L/2, (Z*L/2) - (Z*L/4)) for cancave
        B = (L/2, (Z*L/2) + (Z*L/4))
        C = (L, Z*L)'''
        
        # Points plan
        A = (0.0, 0.0)
        #B = (L/2, (Z*L/2) - (Z*L/4)) for cancave
        B = (L / 2.0, (Z * L / 2.0) + (Z * L / 4.0))
        C = (L, 0)  

        AB = distance(A, B)
        BC = distance(B, C)
        AC = distance(A, C)

        s = (AB + BC + AC) / 2
        area = np.sqrt(max(s * (s - AB) * (s - BC) * (s - AC), 0))
        if area == 0:
            return float('inf')

        R = (AB * BC * AC) / (4 * area)
        return 100 / R  # curvature

    # Function whose root we want: difference between target and actual curve
    def func_to_solve(Z):
        return curve_from_Z(Z) - curve

    # Solve for Z
    Z_solution, = np.fsolve(func_to_solve, Z0)
    return Z_solution


# Example usage:
if __name__ == "__main__":
    L = 25
    Z = 0.01
    radius, curve = circle_from_Z(L, Z)
    print(f"Radius = {radius:.6f}")
    print(f"Curvature = {curve:.6f}")
    

