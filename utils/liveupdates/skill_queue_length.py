# -*- coding: utf-8 -*-
"""Live update that raises the client's skill queue limit from 24 hours.

The limit is enforced by the client, not by the server. The server sends the
rows of the table `liveupdates` to every client at login, and the client runs
the code in them. Nobody has to change their client files.

This writes the migration that adds the row. It needs Python 2.7, because the
row holds Python 2.7 bytecode:

    python2.7 skill_queue_length.py <days> > ../../sql/migrations/<id>.sql

To change the limit later, write a new migration with another number of days.
It replaces the row. Do not edit a migration that has already been applied.
"""

import marshal
import sys

SOURCE = '''
def Run(self, memStream = None):
    # Replaces svc.skillqueue::SkillQueueService.Run, which the client calls once
    # a character is selected. The limit comes first: the client trims the queue
    # to self.timeCutoff, and must not do that with the old value.
    limit = %(days)d * DAY
    self.timeCutoff = limit
    try:
        const.skillQueueTime = limit

        # The original draws one tick per hour and the labels 12 and 24.
        def DrawBars(self, updating = 0):
            bar = self.sr.mainBar
            if bar is None or bar.destroyed:
                return
            l, t, barWidth, h = bar.GetAbsolute()
            if barWidth <= 0:
                return
            inTraining = sm.StartService('skills').SkillInTraining()
            if updating and inTraining is None:
                return
            self.barTimer = 0
            self.barUpdatingTimer = 0
            uix.Flush(self.sr.mainBar)
            uix.Flush(self.sr.timeLine)

            totalTime = const.skillQueueTime
            days = int(totalTime / DAY)
            interval = barWidth / float(days)
            for i in xrange(days + 1):
                uicls.Line(parent=self.sr.timeLine, align=uiconst.RELATIVE, weight=1, left=min(barWidth - 1, int(i * interval)), width=1, height=5)
            uicls.EveHeaderSmall(text='0', parent=self.sr.timeLine, top=5, left=0, state=uiconst.UI_NORMAL)
            if days > 1:
                middle = days // 2
                uicls.EveHeaderSmall(text='%%dd' %% middle, parent=self.sr.timeLine, top=5, left=int(interval * middle) - 5, state=uiconst.UI_NORMAL)
            last = uicls.EveHeaderSmall(text='%%dd' %% days, parent=self.sr.timeLine, top=5, state=uiconst.UI_NORMAL, align=uiconst.TOPRIGHT)
            # Newer clients fit the height of the time line to its labels.
            if 'TIMELINE_BASEHEIGHT' in globals():
                self.sr.timeLine.height = max(TIMELINE_BASEHEIGHT, last.height + 5)

            # The names of the colors depend on the client build.
            if hasattr(self, 'COLOR_SKILL_1'):
                colors = [self.COLOR_SKILL_1, self.COLOR_SKILL_2]
            else:
                colors = [self.lightBlueColor, self.darkerBlueColor]
            left = 0
            barInfo = []
            color = 1
            fill = None
            for key in sm.StartService('skillqueue').GetQueue():
                color = int(not color)
                time = self.allTrainingLengths.get(key, (0, 0))[1]
                if inTraining and key[0] == inTraining.typeID and key[1] == inTraining.skillLevel + 1:
                    if inTraining.skillTrainingEnd is not None:
                        time = inTraining.skillTrainingEnd - blue.os.GetWallclockTime()
                width = max(2, float(time) / totalTime * barWidth)
                intWidth = int(round(width))
                fill = uicls.Fill(parent=bar, name='barfill', align=uiconst.TOLEFT, color=colors[color], width=intWidth)
                barInfo.append((intWidth, int(left), colors[color]))
                left += width

            uicls.Fill(parent=bar, align=uiconst.TOTOP, color=(0.2, 0.2, 0.2, 1), height=19, state=uiconst.UI_DISABLED)
            if left > barWidth:
                self.sr.arrowCont.state = uiconst.UI_DISABLED
                self.sr.arrowSprite.color.SetRGB(colors[color][0], colors[color][1], colors[color][2])
                if fill is not None:
                    fill.align = uiconst.TOALL
                    fill.width = 0
            else:
                self.sr.arrowCont.state = uiconst.UI_HIDDEN
            self.UpdateBars(barInfo)

        # Run the new function in the module of the window. Setting it on the class
        # also works in builds where DrawBars has a decorator, which replacing its
        # code would not.
        window = form.SkillQueue
        module = window.UpdateBars.im_func.func_globals
        module['SKILLQUEUETIME'] = limit
        window.DrawBars = types.FunctionType(DrawBars.func_code, module, 'DrawBars', DrawBars.func_defaults)
    except Exception as e:
        # The window is cosmetic. Never keep the character from logging in for it.
        self.LogError('Failed to update the skill queue window:', e)
        sys.exc_clear()

    # From here on this is the original function.
    self.skillQueue, freeSkillPoints = self.godma.GetSkillHandler().GetSkillQueueAndFreePoints()
    self.skillQueueCache = None
    if freeSkillPoints is not None and freeSkillPoints > 0:
        sm.GetService('skills').SetFreeSkillPoints(freeSkillPoints)
'''

MIGRATION = '''-- +migrate Up
-- Raises the client's skill queue limit from 24 hours to %(days)d days. The client
-- gets this at login. Generated by utils/liveupdates/skill_queue_length.py, which
-- has the source of the bytecode below.
DELETE FROM `liveupdates` WHERE updateName='SkillQueueLength';
INSERT INTO `liveupdates`
    (updateID, updateName, description, machoVersionMin, machoVersionMax, buildNumberMin, buildNumberMax, methodName, objectID, codeType, code)
SELECT COALESCE(MAX(updateID), -1) + 1,
    'SkillQueueLength', 'Skill queue limit of %(days)d days', 1, 330, 1, 500000, 'Run', 'svc.skillqueue::SkillQueueService', 'globalClassMethod',
    0x%(code)s
FROM `liveupdates`;

-- +migrate Down
DELETE FROM `liveupdates` WHERE updateName='SkillQueueLength';
'''


def Compile(days):
    namespace = {}
    exec compile(SOURCE % {'days': days}, 'SkillQueueLength.py', 'exec') in namespace
    return marshal.dumps(namespace['Run'].func_code)


if __name__ == '__main__':
    if sys.version_info[:2] != (2, 7):
        sys.exit('This needs Python 2.7.')
    if len(sys.argv) != 2 or not sys.argv[1].isdigit() or not 1 <= int(sys.argv[1]) <= 365:
        sys.exit('Usage: python2.7 skill_queue_length.py <days, 1 to 365>')
    days = int(sys.argv[1])
    sys.stdout.write(MIGRATION % {'days': days, 'code': Compile(days).encode('hex').upper()})
