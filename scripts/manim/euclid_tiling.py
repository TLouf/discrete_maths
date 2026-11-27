"""Manim of Euclidean algorithm as tiling an a x b rectangle with the largest squares.

EuclidBezout continues with the extended algorithm: each step is solved for its
remainder, then the equations are substituted back, bottom-up, to write the gcd
as a linear combination of a and b (Bézout coefficients).
"""

from manim import *

PALETTE = [BLUE_C, GREEN_C, ORANGE, PURPLE_C, RED_C, TEAL_C]


class EuclidTiling(Scene):
    A = 48  # width
    B = 18  # height

    def construct(self):
        a, b = self.A, self.B
        self.steps = []  # (big, q, small, r) for each division big = q*small + r
        W, H = 7.5, 4.6
        u = min(W / a, H / b)  # scene units per grid unit
        origin = np.array(
            [-6.2, b * u / 2, 0]
        )  # top-left corner (rectangle centred vertically)
        PANEL_L, PANEL_W = 1.8, 5.1  # left edge / width of the text panel on the right

        def fit(m):
            """Shrink a mobject to fit the panel width."""
            if m.width > PANEL_W:
                m.scale_to_fit_width(PANEL_W)
            return m

        def to_panel(m, below, buff=0.4):
            """Place m under `below`, left-aligned on the panel edge."""
            fit(m).next_to(below, DOWN, buff=buff)
            m.align_to(np.array([PANEL_L, 0, 0]), LEFT)
            return m

        def rect(x, y, w, h, **kw):
            """Rectangle whose top-left grid corner is (x, y) (y grows downwards)."""
            r = Rectangle(width=w * u, height=h * u, **kw)
            r.move_to(origin + np.array([(x + w / 2) * u, -(y + h / 2) * u, 0]))
            return r

        title = MathTex(rf"\gcd({a},{b})", font_size=48).to_edge(UP, buff=0.4)
        title.align_to(np.array([PANEL_L, 0, 0]), LEFT)
        subtitle = to_panel(
            Text("Tile the rectangle with\nthe largest possible squares", font_size=22),
            title,
            buff=0.2,
        )

        outline = rect(0, 0, a, b, stroke_color=WHITE, stroke_width=4)
        dim_a = MathTex(str(a)).next_to(outline, UP, buff=0.15)
        dim_b = MathTex(str(b)).next_to(outline, LEFT, buff=0.15)
        self.play(Write(title), FadeIn(subtitle))
        self.play(Create(outline), Write(dim_a), Write(dim_b))
        self.wait(0.5)

        # Equations column
        eqs = VGroup()
        eq_anchor = np.array([PANEL_L, subtitle.get_bottom()[1] - 0.4, 0])

        x = y = 0
        w, h = a, b
        step = 0
        while True:
            step += 1
            color = PALETTE[(step - 1) % len(PALETTE)]
            horizontal = w >= h  # squares side by side along x
            s = min(w, h)
            L = max(w, h)
            q, r = divmod(L, s)

            # Highlight the current region
            region = rect(x, y, w, h, stroke_color=YELLOW, stroke_width=6)
            self.play(Create(region), run_time=0.6)

            # Slice off q squares, one at a time
            squares = VGroup()
            for i in range(q):
                sx, sy = (x + i * s, y) if horizontal else (x, y + i * s)
                sq = rect(
                    sx,
                    sy,
                    s,
                    s,
                    stroke_color=WHITE,
                    stroke_width=2,
                    fill_color=color,
                    fill_opacity=0.55,
                )
                lab = MathTex(str(s), font_size=max(14, min(36, 80 * s * u / 2.5)))
                lab.move_to(sq)
                squares.add(VGroup(sq, lab))
            for sq in squares:
                self.play(FadeIn(sq, scale=1.2), run_time=0.5)

            # Equation L = q * s + r
            big, small = (w, h) if horizontal else (h, w)
            self.steps.append((big, q, small, r))
            eq = MathTex(rf"{big} = {q}\cdot {small} + {r}", font_size=34, color=color)
            eqs.add(eq)
            eqs.arrange(DOWN, aligned_edge=LEFT, buff=0.3).move_to(
                eq_anchor, aligned_edge=UL
            )
            self.play(Write(eq), FadeOut(region), run_time=0.7)

            if r == 0:
                break

            # Remainder becomes the new rectangle
            if horizontal:
                x, w = x + q * s, r
            else:
                y, h = y + q * s, r
            note = Text(f"remainder {r}: repeat on the {w}×{h} leftover", font_size=20)
            to_panel(note, eqs)
            self.play(FadeIn(note), run_time=0.5)
            self.wait(0.6)
            self.play(FadeOut(note), run_time=0.3)

        # Termination: last squares fill the leftover exactly
        g = s
        self.wait(0.5)
        done = Text(
            "No remainder: the last squares fit exactly!", font_size=20, color=YELLOW
        )
        to_panel(done, eqs)
        self.play(FadeIn(done))
        self.wait(0.8)

        # Correctness: g-sized grid tiles the whole rectangle
        grid = VGroup()
        for i in range(1, a // g):
            grid.add(
                Line(
                    origin + RIGHT * i * g * u,
                    origin + RIGHT * i * g * u + DOWN * b * u,
                )
            )
        for j in range(1, b // g):
            grid.add(
                Line(
                    origin + DOWN * j * g * u, origin + DOWN * j * g * u + RIGHT * a * u
                )
            )
        grid.set_stroke(YELLOW, width=1.5, opacity=0.9)
        why = Text(
            f"Every square has side {g}, so {g} divides both {a} and {b}", font_size=20
        )
        to_panel(why, done, buff=0.3)
        self.play(Create(grid, lag_ratio=0.02), FadeIn(why), run_time=2)
        self.wait(1)

        result = MathTex(rf"\gcd({a},{b}) = {g}", font_size=48, color=YELLOW)
        to_panel(result, why, buff=0.5)
        self.play(Write(result))
        self.play(Circumscribe(result, color=YELLOW))
        self.wait(2)

        # Kept for subclasses that continue the animation.
        self.title, self.eqs, self.g = title, eqs, g


class EuclidTilingCoprime(EuclidTiling):
    """Coprime example: ends with 1x1 tiles."""

    A = 21
    B = 8


class EuclidBezout(EuclidTiling):
    """Euclid's algorithm, then back-substitution to get the Bézout coefficients.

    Follows the "unrolling" proof of Bézout's identity: each division
    r_{k-1} = q_k r_k + r_{k+1} is solved for its remainder, and starting from
    the last one, remainders are replaced one by one until only a and b remain.
    Remainders keep the colour of the step that produced them (a and b are
    white), so each substitution can be traced back to its equation.
    """

    def construct(self):
        super().construct()
        self.bezout()

    def bezout(self):
        a, b, g = self.A, self.B, self.g
        steps = self.steps
        # rem[0], rem[1] = larger, smaller input; then the nonzero remainders, rem[n] = g.
        rem = [steps[0][0], steps[0][2]] + [r for (_, _, _, r) in steps if r]
        q = [None] + [s[1] for s in steps]  # rem[k-1] = q[k] * rem[k] + rem[k+1]
        n = len(rem) - 1
        FS = 36
        LEFT_X, RIGHT_X, TOP_Y = -6.6, 0.2, 2.35
        RIGHT_W = 6.4

        def col(i):
            return WHITE if i < 2 else PALETTE[(i - 2) % len(PALETTE)]

        def line(parts):
            """MathTex with one submobject per (tex, colour) part."""
            m = MathTex(*[t for t, _ in parts], font_size=FS)
            for piece, (_, c) in zip(m, parts):
                piece.set_color(c)
            if m.width > RIGHT_W:
                m.scale_to_fit_width(RIGHT_W)
            return m

        def term(coef, i, first=False):
            """Parts for coef * rem[i], with an explicit sign unless first."""
            num = [(r"\cdot", WHITE), (str(rem[i]), col(i))]
            if first:
                return [(str(coef), WHITE)] + num
            return [("+" if coef >= 0 else "-", WHITE), (str(abs(coef)), WHITE)] + num

        lhs = [(str(g), YELLOW), ("=", WHITE)]

        # --- Clear the tiling, keep the equations -------------------------------
        keep = set(self.eqs.submobjects) | {self.title}
        self.play(*[FadeOut(m) for m in self.mobjects if m not in keep], run_time=0.8)
        new_title = MathTex(
            rf"\gcd({a},{b}) = {g} = {a}\,x + {b}\,y",
            r"\quad x, y \in \mathbb{Z}\,?",
            font_size=44,
        ).to_edge(UP, buff=0.4)
        self.play(Transform(self.title, new_title))

        # --- Left column: solve each step for its remainder ---------------------
        head_l = Text("1. Solve each step for its remainder", font_size=22)
        head_l.move_to([LEFT_X, TOP_Y, 0], aligned_edge=UL)
        defs = VGroup()
        for k in range(1, n):  # rem[k+1] = rem[k-1] - q[k] * rem[k]
            m = MathTex(
                str(rem[k + 1]),
                "=",
                str(rem[k - 1]),
                "-",
                str(q[k]),
                r"\cdot",
                str(rem[k]),
                font_size=FS,
            )
            m[0].set_color(col(k + 1))
            m[2].set_color(col(k - 1))
            m[6].set_color(col(k))
            defs.add(m)
        if len(defs):
            defs.arrange(DOWN, aligned_edge=LEFT, buff=0.35)
            defs.next_to(head_l, DOWN, aligned_edge=LEFT, buff=0.4)
        self.play(FadeIn(head_l))
        self.play(
            *[ReplacementTransform(self.eqs[k], defs[k]) for k in range(len(defs))],
            FadeOut(self.eqs[-1]),  # the last division has remainder 0
            run_time=1.5,
        )
        self.wait(0.8)

        # --- Right column: substitute back, bottom-up ---------------------------
        head_r = Text("2. Substitute back, from the last one up", font_size=22)
        head_r.move_to([RIGHT_X, TOP_Y, 0], aligned_edge=UL)
        self.play(FadeIn(head_r))

        if n == 1:
            # b divides a: no remainder at all, gcd = b.
            alpha, beta, i = 0, 1, 0
            cur = line(lhs + term(0, 0, first=True) + term(1, 1))
            cur.next_to(head_r, DOWN, aligned_edge=LEFT, buff=0.4)
            self.play(Write(cur))
        else:
            # g = rem[n] = 1 * rem[n-2] - q[n-1] * rem[n-1]
            alpha, beta, i = 1, -q[n - 1], n - 2
            cur = line(lhs + term(alpha, i, first=True) + term(beta, i + 1))
            cur.next_to(head_r, DOWN, aligned_edge=LEFT, buff=0.4)
            box = SurroundingRectangle(defs[-1], color=YELLOW, buff=0.1)
            self.play(Create(box))
            self.play(TransformFromCopy(defs[-1], cur), run_time=1.2)
            self.play(FadeOut(box), defs[-1].animate.set_opacity(0.35))
            self.wait(0.5)

        while i > 0:
            d = defs[i - 1]  # defines rem[i+1], the last term of the current line
            box_cur = SurroundingRectangle(cur[-1], color=YELLOW, buff=0.08)
            box_def = SurroundingRectangle(d, color=YELLOW, buff=0.1)
            self.play(Create(box_cur), Create(box_def))

            # alpha*rem[i] + beta*(rem[i-1] - q[i]*rem[i])
            head = (
                lhs
                + term(alpha, i, first=True)
                + [
                    ("+" if beta >= 0 else "-", WHITE),
                    (str(abs(beta)), WHITE),
                    (r"\cdot", WHITE),
                ]
            )
            paren = [
                ("(", WHITE),
                (str(rem[i - 1]), col(i - 1)),
                ("-", WHITE),
                (str(q[i]), WHITE),
                (r"\cdot", WHITE),
                (str(rem[i]), col(i)),
                (")", WHITE),
            ]
            subst = line(head + paren)
            subst.next_to(cur, DOWN, aligned_edge=LEFT, buff=0.3)
            p0 = len(head)
            self.play(
                FadeIn(subst[:p0]),
                TransformFromCopy(d[2:], subst[p0 + 1 : p0 + 6]),
                FadeIn(subst[p0]),
                FadeIn(subst[p0 + 6]),
                run_time=1.2,
            )
            self.play(FadeOut(box_cur), FadeOut(box_def), d.animate.set_opacity(0.35))

            # Collect the two rem[i] terms.
            self.play(
                Indicate(subst[4], color=YELLOW), Indicate(subst[p0 + 5], color=YELLOW)
            )
            alpha, beta, i = beta, alpha - beta * q[i], i - 1
            regrouped = line(lhs + term(alpha, i, first=True) + term(beta, i + 1))
            regrouped.move_to(subst, aligned_edge=LEFT)
            self.play(TransformMatchingShapes(subst, regrouped), run_time=1.2)
            cur = regrouped
            self.wait(0.5)

        # --- Result ---------------------------------------------------------------
        # g = alpha * rem[0] + beta * rem[1]; map back to (a, b) in case b > a.
        x, y = (alpha, beta) if rem[0] == a else (beta, alpha)
        self.play(Create(SurroundingRectangle(cur, color=YELLOW, buff=0.12)))
        p, r_ = alpha * rem[0], beta * rem[1]
        check = MathTex(
            rf"\text{{check: }} {p} {'+' if r_ >= 0 else '-'} {abs(r_)} = {g}",
            font_size=30,
            color=GRAY_B,
        )
        check.next_to(cur, DOWN, aligned_edge=LEFT, buff=0.35)
        self.play(FadeIn(check))

        result = MathTex(rf"x = {x}, \quad y = {y}", font_size=44, color=YELLOW)
        result.next_to(check, DOWN, aligned_edge=LEFT, buff=0.5)
        unique = MathTex(
            rf"\text{{(not unique: }} x + {b // g}k,\ y - {a // g}k \text{{ also work)}}",
            font_size=26,
            color=GRAY_B,
        )
        unique.next_to(result, DOWN, aligned_edge=LEFT, buff=0.2)
        if unique.width > RIGHT_W:
            unique.scale_to_fit_width(RIGHT_W)
        self.play(Write(result))
        self.play(Circumscribe(result, color=YELLOW), FadeIn(unique))

        if g == 1 and b > 1:
            inv = MathTex(
                rf"{a}\cdot({x}) \equiv 1 \pmod{{{b}}}",
                r"\;\Rightarrow\;",
                rf"{a}^{{-1}} \equiv {x % b} \pmod{{{b}}}",
                font_size=34,
            )
            if inv.width > RIGHT_W:
                inv.scale_to_fit_width(RIGHT_W)
            inv.next_to(unique, DOWN, aligned_edge=LEFT, buff=0.45)
            self.play(Write(inv[0]))
            self.play(Write(inv[1:]))
            self.play(Circumscribe(inv[2], color=YELLOW))
        self.wait(2)


class EuclidBezoutCoprime(EuclidBezout):
    """Coprime example: the Bézout coefficient of a is its inverse modulo b."""

    A = 21
    B = 8
