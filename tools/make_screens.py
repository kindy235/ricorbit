"""The screens: the title, the pause, the controls, the settings, the end of a run and of a
match, and the HUD. make_scene.py calls `make_screens` with its editor. What is chosen in them
and what is written on them is assets/scripts/screens.as's.

Sizes are for a picture 720 high, and grow with it. Words are what a choice is made
of: gold is where the player is.
"""
from moon_map import tuning

FONT_SIZE = 16.0        # of a label's font, which `scale` is times of
PALE = [0.86, 0.80, 0.70, 1.0]
FAINT = [0.52, 0.49, 0.45, 1.0]
GOLD = [1.0, 0.60, 0.16, 1.0]
DEEP = [1.0, 0.36, 0.05, 1.0]
DULL = [0.16, 0.14, 0.12, 0.9]      # what is set, and nobody is at it
WARM = [0.42, 0.25, 0.08, 1.0]      # and when somebody is
LEFT = 96.0             # where the words of a menu begin

CREDITS = (('A GAME BY', 'ABOUBACAR BAH'), ('MADE WITH', 'ORBITUS'))
HOW = 'MADE BY AI, USING THE ORBITUS AUTOMATION API'
RIGHTS = ('\u00a9 2026 ABOUBACAR BAH. FREE TO PLAY AND TO SHARE, NOT TO SELL.\n'
          'WHAT ORBITUS IS BUILT ON HAS LICENCES OF ITS OWN: THIRD_PARTY_NOTICES, BESIDE THE GAME.')

# What each action of assets/input.json is for. What is pressed for it, controls.as asks the engine.
CONTROLS = (('move', 'WALK'), ('look', 'LOOK'), ('fire', 'FIRE'), ('catch', 'CATCH A ROUND, FACING IT'),
            ('jump', 'JUMP OVER ONE'), ('crouch', 'CROUCH UNDER ONE'), ('pause', 'STOP'))


class Screens:
    def __init__(self, ed):
        self.ed = ed

    def canvas(self, name, order, cancel=None):
        e = self.ed.entity(name, 'ui.canvas')
        self.ed.set(e, 'UICanvasComponent', scaleMode='with_screen', referenceSize=[1280.0, 720.0], matchHeight=1.0, order=order,
                    modal=cancel is not None, cancelAction=cancel or '')
        return e

    def rect(self, e, left, top, wide, high, anchor=(0.0, 0.0)):
        self.ed.set(e, 'UIRectComponent', anchorMin=list(anchor), anchorMax=list(anchor), offsetMin=[left, top],
                    offsetMax=[left + wide, top + high])

    def words(self, name, parent, says, size, colour, align='LEFT'):
        e = self.ed.entity(name, 'ui.label', parent)
        self.ed.set(e, 'TextComponent', content=says, scale=size / FONT_SIZE, color=colour, alignment=align, verticalAlignment='middle')
        return e

    def part(self, e, name):
        """What the template put under @e by that name."""
        return next(x['id'] for x in self.ed.call('scene.entities')['entities'] if x['parent'] == e and x['name'] == name)

    def ground(self, parent, tint):
        """Dark over what is behind, from edge to edge."""
        e = self.ed.entity('Ground', 'ui.panel', parent)
        self.ed.set(e, 'UIRectComponent', anchorMin=[0.0, 0.0], anchorMax=[1.0, 1.0], offsetMin=[0.0, 0.0], offsetMax=[0.0, 0.0])
        self.ed.set(e, 'UIPanelComponent', color=tint, cornerRadius=0.0, borderWidth=0.0)

    def choice(self, name, parent, says, action):
        """Words that can be chosen: with no panel of its own, its colours are the words'."""
        e = self.words(name, parent, says, 26.0, PALE)
        self.rect(e, 0.0, 0.0, 360.0, 44.0)
        self.ed.add(e, 'UIInteractiveComponent', action=action, highlighted=GOLD, pressed=DEEP)
        return e

    def choices(self, parent, top, *given):
        e = self.ed.entity('Choices', 'ui.stack', parent)
        self.rect(e, LEFT, top, 360.0, 52.0 * len(given))
        self.ed.set(e, 'UIStackComponent', spacing=8.0, padding=[0.0, 0.0, 0.0, 0.0])
        for name, says, action in given:
            self.choice(name, e, says, action)

    def make_title(self):
        c = self.canvas('Title', 10, cancel='')
        self.rect(self.words('Name', c, 'RICORBIT', 92.0, PALE), LEFT - 6.0, 128.0, 460.0, 120.0)
        self.choices(c, 296.0, ('Waves', 'AGAINST THE MACHINES', 'waves'), ('Deathmatch', 'DEATHMATCH', 'deathmatch'),
                     ('To Controls', 'CONTROLS', 'Controls'), ('To Settings', 'SETTINGS', 'Settings'), ('To Credits', 'CREDITS', 'Credits'),
                     ('Leave', 'LEAVE', 'leave'))
        self.rect(self.words('Best', c, '', 17.0, FAINT), LEFT, -74.0, 620.0, 28.0, anchor=(0.0, 1.0))

    def make_pause(self):
        c = self.canvas('Pause', 10, cancel='go on')
        self.ground(c, [0.004, 0.005, 0.010, 0.72])
        self.rect(self.words('Name', c, 'HELD', 60.0, PALE), LEFT, 178.0, 620.0, 90.0)
        self.choices(c, 300.0, ('Go On', 'GO ON', 'go on'), ('Again', 'BEGIN AGAIN', 'again'), ('To Controls', 'CONTROLS', 'Controls'),
                     ('To Settings', 'SETTINGS', 'Settings'), ('To Title', 'LEAVE THIS RUN', 'title'))

    def make_ending(self):
        c = self.canvas('Ending', 10, cancel='title')
        self.ground(c, [0.004, 0.005, 0.010, 0.66])
        self.rect(self.words('What', c, '', 60.0, PALE), LEFT, 84.0, 900.0, 80.0)
        self.rect(self.words('More', c, '', 20.0, FAINT), LEFT, 166.0, 900.0, 32.0)
        body = self.ed.entity('Body', 'ui.stack', c)      # so the choices come up where there is no board
        self.rect(body, LEFT, 222.0, 1000.0, 360.0)
        self.ed.set(body, 'UIStackComponent', spacing=36.0, padding=[0.0, 0.0, 0.0, 0.0])
        # How everybody stood: a column of words for each thing that is counted.
        board = self.ed.entity('Board', 'ui.stack', body)
        self.rect(board, 0.0, 0.0, 1000.0, 212.0)
        self.ed.set(board, 'UIStackComponent', direction='horizontal', spacing=0.0, padding=[0.0, 0.0, 0.0, 0.0])
        for i, wide in enumerate((190.0, 110.0, 90.0, 90.0, 90.0, 110.0, 100.0, 140.0)):
            column = self.words('Column %d' % (i + 1), board, '', 18.0, PALE, 'LEFT' if i == 0 else 'RIGHT')
            self.ed.set(column, 'TextComponent', verticalAlignment='top')
            self.rect(column, 0.0, 0.0, wide, 212.0)
        self.choices(body, 0.0, ('Again', 'AGAIN', 'again'), ('To Title', 'LEAVE', 'title'))

    def make_settings(self):
        ed = self.ed
        c = self.canvas('Settings', 20, cancel='done')
        self.ground(c, [0.004, 0.005, 0.010, 0.80])
        self.rect(self.words('Name', c, 'SETTINGS', 60.0, PALE), LEFT, 84.0, 620.0, 80.0)
        rows = ed.entity('Rows', 'ui.stack', c)
        self.rect(rows, LEFT, 196.0, 760.0, 6 * 48.0)
        ed.set(rows, 'UIStackComponent', spacing=8.0, padding=[0.0, 0.0, 0.0, 0.0])

        def row(name, says):
            e = ed.entity(name, 'ui.element', rows)
            self.rect(e, 0.0, 0.0, 760.0, 40.0)
            self.rect(self.words('Name', e, says, 20.0, PALE), 0.0, 0.0, 330.0, 40.0)
            return e

        def slider(name, says, least, most, step):
            e = row(name, says)
            bar = ed.entity('Set', 'ui.slider', e)
            self.rect(bar, 350.0, 14.0, 300.0, 12.0)
            ed.set(bar, 'UIRangeComponent', min=least, max=most, step=step, value=least)
            ed.set(bar, 'UIPanelComponent', color=DULL)
            ed.set(bar, 'UIInteractiveComponent', action='set', highlighted=WARM, pressed=WARM)
            ed.set(self.part(bar, 'Fill'), 'UIPanelComponent', color=[0.62, 0.55, 0.46, 1.0])
            ed.set(self.part(bar, 'Handle'), 'UIPanelComponent', color=PALE)
            self.rect(self.words('Says', e, '', 20.0, FAINT, 'RIGHT'), 670.0, 0.0, 90.0, 40.0)

        def toggle(name, says):
            e = row(name, says)
            box = ed.entity('Set', 'ui.toggle', e)
            self.rect(box, 350.0, 7.0, 26.0, 26.0)
            ed.set(box, 'UIPanelComponent', color=DULL, cornerRadius=6.0)
            ed.set(box, 'UIInteractiveComponent', action='set', highlighted=WARM, pressed=WARM)
            mark = self.part(box, 'Mark')
            ed.set(mark, 'UIPanelComponent', color=PALE)
            ed.set(mark, 'UIRectComponent', offsetMin=[6.0, 6.0], offsetMax=[-6.0, -6.0])
        slider('Volume', 'VOLUME', 0.0, 1.0, 0.05)
        slider('Look', 'HOW FAST YOU LOOK', 0.2, 3.0, 0.1)
        slider('Wide', 'HOW MUCH YOU SEE', 60.0, 100.0, 1.0)
        toggle('Upside Down', 'LOOK UPSIDE DOWN')
        toggle('Shakes', 'THE VIEW SHAKES')
        toggle('Rumbles', 'THE GAMEPAD SHAKES')
        self.choices(c, 556.0, ('Done', 'DONE', 'done'))

    def make_controls(self):
        ed = self.ed
        c = self.canvas('Controls', 20, cancel='done')
        self.ground(c, [0.004, 0.005, 0.010, 0.80])
        self.rect(self.words('Name', c, 'CONTROLS', 60.0, PALE), LEFT, 84.0, 620.0, 80.0)
        self.rect(self.words('Of The Keys', c, 'KEYBOARD AND MOUSE', 15.0, FAINT), LEFT + 400.0, 182.0, 330.0, 28.0)
        self.rect(self.words('Of The Buttons', c, 'GAMEPAD', 15.0, FAINT), LEFT + 760.0, 182.0, 330.0, 28.0)
        rows = ed.entity('Rows', 'ui.stack', c)
        self.rect(rows, LEFT, 216.0, 1090.0, len(CONTROLS) * 44.0)
        ed.set(rows, 'UIStackComponent', spacing=4.0, padding=[0.0, 0.0, 0.0, 0.0])
        for action, says in CONTROLS:
            row = ed.entity(action, 'ui.element', rows)
            self.rect(row, 0.0, 0.0, 1090.0, 40.0)
            self.rect(self.words('Name', row, says, 20.0, FAINT), 0.0, 0.0, 380.0, 40.0)
            self.rect(self.words('Keys', row, '', 20.0, PALE), 400.0, 0.0, 340.0, 40.0)
            self.rect(self.words('Buttons', row, '', 20.0, PALE), 760.0, 0.0, 330.0, 40.0)
        self.choices(c, 556.0, ('Done', 'BACK', 'done'))

    def make_credits(self):
        c = self.canvas('Credits', 20, cancel='done')
        self.ground(c, [0.004, 0.005, 0.010, 0.80])
        self.rect(self.words('Name', c, 'CREDITS', 60.0, PALE), LEFT, 84.0, 620.0, 80.0)
        rows = self.ed.entity('Rows', 'ui.stack', c)
        self.rect(rows, LEFT, 208.0, 1080.0, len(CREDITS) * 104.0)
        self.ed.set(rows, 'UIStackComponent', spacing=24.0, padding=[0.0, 0.0, 0.0, 0.0])
        for what, whose in CREDITS:
            row = self.ed.entity('Credit', 'ui.element', rows)
            self.rect(row, 0.0, 0.0, 1080.0, 80.0)
            self.rect(self.words('Credited With', row, what, 18.0, FAINT), 0.0, 0.0, 1080.0, 28.0)
            self.rect(self.words('Credited', row, whose, 36.0, PALE), 0.0, 30.0, 1080.0, 50.0)
        self.rect(self.words('Made How', c, HOW, 20.0, PALE), LEFT, 418.0, 1080.0, 32.0)
        self.rect(self.words('Rights', c, RIGHTS, 15.0, FAINT), LEFT, 466.0, 1080.0, 52.0)
        self.choices(c, 556.0, ('Done', 'BACK', 'done'))

    def make_hud(self):
        ed = self.ed
        c = self.canvas('Screen', 0)

        def image(name, parent, left, top, size, tint, anchor=(0.0, 0.0)):
            e = ed.entity(name, 'ui.element', parent)
            ed.add(e, 'SpriteComponent', space='ui')
            ed.drop(e, 'assets/textures/dot.png', component='SpriteComponent')
            self.rect(e, left, top, size, size, anchor)
            ed.set(e, 'SpriteComponent', tint=tint)
        # Red over everything, for the moment after a hit.
        hurt = ed.entity('Hurt', 'ui.element', c)
        ed.set(hurt, 'UIRectComponent', anchorMin=[0.0, 0.0], anchorMax=[1.0, 1.0], offsetMin=[0.0, 0.0], offsetMax=[0.0, 0.0])
        ed.add(hurt, 'SpriteComponent', space='ui', tint=[0.0, 0.0, 0.0, 0.0])
        for i in range(int(tuning('PLAYER_HEALTH'))):
            image('Heart %d' % (i + 1), c, 32.0 + i * 30.0, 30.0, 24.0, [0.5, 1.7, 2.0, 1.0])
        for i in range(int(tuning('MAGAZINE'))):
            image('Chamber %d' % (i + 1), c, 32.0 + i * 20.0, 64.0, 16.0, [2.4, 1.5, 0.5, 1.0])

        def line(name, left, top, wide, size, colour=PALE, align='LEFT', anchor=(0.0, 0.0)):
            self.rect(self.words(name, c, '', size, colour, align), left, top, wide, 1.4 * size, anchor)
        line('Wave Text', 32.0, 90.0, 400.0, 18.0)
        # A deathmatch's: a row for each who plays it, and under them the last hits.
        for i in range(int(tuning('FIGHTERS'))):
            line('Points %d' % (i + 1), 22.0, 124.0 + 22.0 * i, 40.0, 17.0, align='RIGHT')
            line('Name %d' % (i + 1), 74.0, 124.0 + 22.0 * i, 200.0, 17.0)
        for i in range(4):
            line('Told %d' % (i + 1), 32.0, 268.0 + 20.0 * i, 460.0, 14.0)
        # What a new player has not done yet: what to press, and what for.
        for name, left, wide, colour in (('Press', 32.0, 200.0, [1.0, 0.86, 0.50, 1.0]), ('To Do', 220.0, 400.0, PALE)):
            e = self.words(name, c, '', 16.0, colour)
            ed.set(e, 'TextComponent', verticalAlignment='bottom')
            self.rect(e, left, -152.0, wide, 120.0, anchor=(0.0, 1.0))
        self.rect(self.words('Message', c, '', 30.0, [1.0, 0.90, 0.74, 0.0], 'CENTER'), -500.0, 132.0, 1000.0, 90.0, anchor=(0.5, 0.0))
        self.rect(self.words('Tally', c, '', 20.0, [1.0, 0.86, 0.50, 0.0], 'CENTER'), -300.0, 46.0, 600.0, 30.0, anchor=(0.5, 0.5))


def make_screens(ed):
    s = Screens(ed)
    s.make_hud()
    s.make_title()
    s.make_pause()
    s.make_ending()
    s.make_controls()
    s.make_settings()
    s.make_credits()
