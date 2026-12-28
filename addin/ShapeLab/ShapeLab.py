"""ShapeLab – Autodesk Fusion Python add-in."""
import json
import threading
import time
import traceback
from math import hypot
from pathlib import Path
import adsk.core as core
import adsk.fusion as fusion
from . import geometry as geo
from . import persistence as storage
from . import localization as loc
from . import updates

APP = core.Application.get()
UI = APP.userInterface
# Fusion command definition IDs must use letters, digits, and underscores only.
CMD = 'ShapeLab_GenerateContour'
PANEL = 'SolidCreatePanel'
WORKSPACE = 'FusionSolidEnvironment'
HANDLERS = []
SESSIONS = []
PROJECT_URL = 'https://github.com/der-pw/ShapeLab-for-Fusion'

def _manifest_version():
    try:
        return str(json.loads((Path(__file__).parent/'ShapeLab.manifest').read_text(encoding='utf-8'))['version']).strip()
    except Exception:
        return ''

def _build_info():
    version=_manifest_version()
    commit=''
    try:
        data=json.loads((Path(__file__).parent/'build.json').read_text(encoding='utf-8'))
        version=str(data.get('version') or version).strip()
        commit=str(data.get('commit') or '').strip()
    except Exception:
        pass
    return version,commit

def _log(message):
    try:
        APP.log('ShapeLab: '+message)
    except Exception:
        pass

def _report():
    _log(traceback.format_exc())

def _event(event, base, callback, keep):
    class Handler(base):
        def __init__(self):
            super().__init__()
        def notify(self, args):
            try:
                callback(args)
            except Exception:
                _report()
    handler=Handler()
    event.add(handler)
    keep.append(handler)
    return handler

def _point(p):
    return core.Point3D.create(p[0]/10,p[1]/10,0)

def _plane(component, name):
    planes={'XY':component.xYConstructionPlane,
            'XZ':component.xZConstructionPlane,
            'YZ':component.yZConstructionPlane}
    if name in planes:
        return planes[name]
    for i in range(component.constructionPlanes.count):
        plane=component.constructionPlanes.item(i)
        if plane.entityToken==name:
            return plane
    raise ValueError(_t('Selected construction plane is no longer available.'))

def _plane_options(component):
    options=[('XY','XY'),('XZ','XZ'),('YZ','YZ')]
    used={label for label,_ in options}
    for i in range(component.constructionPlanes.count):
        plane=component.constructionPlanes.item(i)
        label=plane.name or _t('Construction Plane')
        if label in used:
            base=label
            suffix=2
            while label in used:
                label=f'{base} ({suffix})'
                suffix+=1
        used.add(label)
        options.append((label,plane.entityToken))
    return options

def _plane_dropdown(inputs,component,value):
    item=inputs.addDropDownCommandInput('plane',_t('Sketch Plane'),core.DropDownStyles.TextListDropDownStyle)
    options=_plane_options(component)
    selected=value
    if not any(token==value for _,token in options):
        selected='XY'
    for label,token in options:
        item.listItems.add(label,token==selected,token)
    return item

def _t(value):
    return loc.text(value)

def _make_sketch(c, component, name):
    sk=component.sketches.add(_plane(component,c.plane))
    if not sk:
        raise RuntimeError(_t('Could not create the sketch.'))
    try:
        sk.name=name
        if c.family=='Squircle' and c.corner_style=='Circular Radius' and c.mode=='Precision':
            segments=geo.rounded_segments(c)
            if not segments:
                raise RuntimeError(_t('Circular-radius contour contains no segments.'))
            first=sk.sketchPoints.add(_point(segments[0][0]))
            previous=first
            for i,seg in enumerate(segments):
                end=first if i==len(segments)-1 else sk.sketchPoints.add(_point(seg[-1]))
                if len(seg)==3:
                    curve=sk.sketchCurves.sketchArcs.addByThreePoints(previous,_point(seg[1]),end)
                else:
                    curve=sk.sketchCurves.sketchLines.addByTwoPoints(previous,end)
                if not curve:
                    raise RuntimeError(_t('Could not create a line or circular arc.'))
                previous=end
        else:
            points=geo.contour(c)
            coll=core.ObjectCollection.create()
            for p in points: coll.add(_point(p))
            spline=sk.sketchCurves.sketchFittedSplines.add(coll)
            if not spline:
                raise RuntimeError(_t('Could not create the spline.'))
            spline.isClosed=True
            if not spline.isClosed:
                raise RuntimeError(_t('Fusion could not close the spline periodically.'))
        if sk.profiles.count != 1:
            raise RuntimeError(_t('Fusion did not detect exactly one closed profile. Increase the resolution or reduce the shape depth.'))
        return sk
    except Exception:
        try: sk.deleteMe()
        except Exception: _report()
        raise
def _measurement(c,sk):
    if c.family=='Squircle' and c.corner_style=='Circular Radius' and c.mode=='Precision':
        return _t('Closed profile · circular arcs and straight edges.')
    spline=sk.sketchCurves.sketchFittedSplines.item(0)
    evaluator=spline.geometry.evaluator
    ok,t0,t1=evaluator.getParameterExtents()
    if not ok: raise RuntimeError(_t('Spline measurement failed.'))
    ok,pts=evaluator.getStrokes(t0,t1,.0001) # 0.001 mm in Fusion's cm
    if not ok or not pts: raise RuntimeError(_t('Spline measurement failed.'))
    xy=[(p.x*10,p.y*10) for p in pts]
    if c.sizing=='XY':
        x0,y0,x1,y1=geo.bounds(xy)
        w,h=x1-x0,y1-y0
        err=max(abs(w-c.width),abs(h-c.height))
        label=f'{w:.3f} × {h:.3f} mm'
    else:
        radius=max(hypot(x,y) for x,y in xy)
        err=abs(radius-c.radius)
        label=_t('Circumradius {radius:.3f} mm').format(radius=radius)
    if c.mode=='Precision' and err>.05:
        raise ValueError(_t('Outer-dimension error {err:.3f} mm. Increase precision or reduce shape depth.').format(err=err))
    return _t('Closed · {label} · {count} fit points.').format(label=label,count=geo.point_count(c))

def _dropdown(inputs,id,name,values,value):
    item=inputs.addDropDownCommandInput(id,_t(name),core.DropDownStyles.TextListDropDownStyle)
    for v in values:
        label=v if id=='preset' else _t(v)
        canonical=v if id=='preset' else loc.canonical(v)
        if id=='units': canonical=canonical.lower()
        item.listItems.add(label,canonical==value,'')
    return item

def _float(inputs,id,name,lo,hi,value,step=.1):
    slider=inputs.addFloatSliderCommandInput(id,_t(name),'',lo,hi,False)
    slider.spinStep=step
    slider.valueOne=value
    return slider

def _integer(inputs,id,name,lo,hi,value):
    slider=inputs.addIntegerSliderCommandInput(id,_t(name),lo,hi,False)
    slider.spinStep=1
    slider.valueOne=value
    return slider

def _mm(inputs,id,name,value):
    return inputs.addValueInput(id,_t(name),'mm',core.ValueInput.createByReal(value/10))

class Session:
    def __init__(self,cmd,component):
        self.cmd=cmd
        self.component=component
        self.inputs=cmd.commandInputs
        self.keep=[]
        self.busy=False
        self.preview_sketch=None
        self.data=storage.load()
        try:
            self.initial=geo.Settings.from_dict(self.data['last'])
            geo.validate(self.initial)
        except Exception:
            self.initial=geo.Settings()
        if not isinstance(self.data.get('presets'),dict):
            self.data['presets']={}
        if not isinstance(self.data.get('update_check_v2'),dict):
            self.data['update_check_v2']={}
        self.local_version,self.local_commit=_build_info()
        cache=self.data['update_check_v2']
        self.update_result={k:str(cache[k]) for k in ('version','commit','tag','url') if cache.get(k)}
        self.update_ready=bool(self.update_result)
        self.update_fresh=False
        self.update_applied=False
        try:
            due=time.time()-float(cache.get('last_check',0))>=86400
        except (TypeError,ValueError):
            due=True
        if due:
            self.update_ready=False
            threading.Thread(target=self._fetch_update,daemon=True).start()
        c=self.initial
        i=self.inputs
        _dropdown(i,'preset','Load Preset',['—']+sorted(k for k in self.data['presets'] if k!='—'),'—')
        delete_button=i.addBoolValueInput('delete_preset_now',_t('Delete Preset…'),False,'',False)
        delete_button.isEnabled=False
        _dropdown(i,'family','Shape',geo.FAMILIES,c.family)
        _dropdown(i,'mode','Output',['Precision','Sculpt'],c.mode)
        _plane_dropdown(i,component,c.plane)
        _dropdown(i,'sizing','Size Definition',['XY','Radius'],c.sizing)
        _mm(i,'width','Outer Size X',c.width)
        _mm(i,'height','Outer Size Y',c.height)
        _mm(i,'radius','Circumradius',c.radius)
        _float(i,'rotation','Rotation (°)',-180,180,c.rotation)
        _dropdown(i,'units','Depth / Radius',['Relative','Absolute'],c.units)
        _integer(i,'n','Waves / Points',3,16,c.n)
        _float(i,'relative','Depth (%)',0,80,c.relative)
        _mm(i,'absolute','Depth (mm)',c.absolute)
        ne=_integer(i,'diagonal_ne','Asymmetry ↗ / ↙ (%)',-100,100,int(round(c.diagonal_ne)))
        ne.tooltip=_t('0: original Wave. Positive: stretch top right. Negative: stretch bottom left. Before rotation; outer dimensions are preserved.')
        nw=_integer(i,'diagonal_nw','Asymmetry ↖ / ↘ (%)',-100,100,int(round(c.diagonal_nw)))
        nw.tooltip=_t('0: original Wave. Positive: stretch top left. Negative: stretch bottom right. Before rotation; outer dimensions are preserved.')
        _dropdown(i,'corner_style','Contour Type',['Superellipse','Circular Radius'],c.corner_style)
        _float(i,'exponent','Squareness',2,12,c.exponent)
        _float(i,'corner_relative','Corner Radius (%)',0,100,c.corner_relative)
        _mm(i,'corner_absolute','Corner Radius (mm)',c.corner_absolute)
        _integer(i,'complexity','Irregularity (Frequencies)',2,8,c.complexity)
        i.addIntegerSpinnerCommandInput('seed',_t('Random Seed'),0,999999,1,c.seed)
        _float(i,'sharpness','Point Sharpness',1,4,c.sharpness)
        _float(i,'twist','Lateral Curvature',-.8,.8,c.twist)
        _integer(i,'segments','Fit Points per Section',4,16,c.segments)
        _integer(i,'quality','Precision per Section',16,48,c.quality)
        i.addBoolValueInput('preview',_t('Live Preview'),True,'',True)
        i.addBoolValueInput('save_preset',_t('Save as Preset'),True,'',False)
        i.addStringValueInput('preset_name',_t('Preset Name'),'')
        i.addTextBoxCommandInput('status','','',2,True)
        version_text=f'ShapeLab v{self.local_version}' if self.local_version else 'ShapeLab'
        i.addTextBoxCommandInput('version_info','',f'{version_text}<br><a href="{PROJECT_URL}">{PROJECT_URL}</a>',2,True)
        update_info=i.addTextBoxCommandInput('update_info','','',1,True)
        update_info.isVisible=False
        self.previous_units=c.units
        self.visibility()
        self._apply_update_result()
        _event(cmd.inputChanged,core.InputChangedEventHandler,self.changed,self.keep)
        _event(cmd.validateInputs,core.ValidateInputsEventHandler,self.validate,self.keep)
        _event(cmd.executePreview,core.CommandEventHandler,self.preview,self.keep)
        _event(cmd.execute,core.CommandEventHandler,self.execute,self.keep)
        _event(cmd.destroy,core.CommandEventHandler,self.destroy,self.keep)

    def obj(self,key):
        return self.inputs.itemById(key)

    def get(self):
        data={}
        dd=('family','mode','plane','sizing','units','corner_style')
        mm=('width','height','radius','absolute','corner_absolute')
        for k in geo.Settings().to_dict():
            o=self.obj(k)
            if k in dd:
                if k=='plane':
                    data[k]=next(token for label,token in _plane_options(self.component)
                                 if label==o.selectedItem.name)
                    continue
                selected=loc.canonical(o.selectedItem.name)
                data[k]=selected.lower() if k=='units' else selected
            elif k in mm: data[k]=o.value*10
            elif k=='seed': data[k]=o.value
            else: data[k]=o.valueOne
        return geo.Settings.from_dict(data)

    def apply(self,c):
        for k,v in c.to_dict().items():
            o=self.obj(k)
            if k in ('family','mode','plane','sizing','units','corner_style'):
                if k=='plane':
                    available={token for _,token in _plane_options(self.component)}
                    if v not in available:
                        v='XY'
                for j in range(o.listItems.count):
                    item=o.listItems.item(j)
                    if (next((token for label,token in _plane_options(self.component)
                              if label==item.name),None)==v if k=='plane'
                            else loc.canonical(item.name)==v):
                        item.isSelected=True
                        break
            elif k in ('width','height','radius','absolute','corner_absolute'):
                o.value=v/10
            elif k=='seed': o.value=v
            elif k in ('diagonal_ne','diagonal_nw'): o.valueOne=int(round(v))
            else: o.valueOne=v
        self.previous_units=c.units
        if c.family=='Squircle' and c.corner_style=='Circular Radius':
            self.obj('rotation').valueOne=0

    def visibility(self):
        c=self.get()
        squ=c.family=='Squircle'
        rr=squ and c.corner_style=='Circular Radius'
        radial=not squ
        visible={
            'width':c.sizing=='XY','height':c.sizing=='XY','radius':c.sizing=='Radius',
            'units':radial or rr,'n':c.family in ('Wave','Twisted Star'),
            'relative':radial and c.units=='relative','absolute':radial and c.units=='absolute',
            'diagonal_ne':c.family=='Wave','diagonal_nw':c.family=='Wave',
            'corner_style':squ,'exponent':squ and not rr,
            'corner_relative':rr and c.units=='relative','corner_absolute':rr and c.units=='absolute',
            'complexity':c.family=='Pebble','seed':c.family=='Pebble',
            'sharpness':c.family=='Twisted Star','twist':c.family=='Twisted Star',
            'segments':c.mode=='Sculpt','quality':c.mode=='Precision' and not rr,
            'preset_name':self.obj('save_preset').value,
        }
        for k,v in visible.items(): self.obj(k).isVisible=v
        self.obj('rotation').isVisible=not rr
        selected=self.obj('preset').selectedItem
        self.obj('delete_preset_now').isEnabled=bool(selected and selected.name in self.data['presets'])

    def status(self,txt):
        self.obj('status').text=_t(txt)

    def refresh_preset_lists(self):
        names=sorted(k for k in self.data['presets'] if k!='—')
        control=self.obj('preset')
        control.listItems.clear()
        control.listItems.add('—',True,'')
        for name in names:
            control.listItems.add(name,False,'')
        self.obj('delete_preset_now').isEnabled=False

    def _fetch_update(self):
        # Background thread: network only, the result is applied on the UI thread.
        try:
            self.update_result=updates.fetch_latest() or {}
            if not self.update_result:
                _log('Update check failed or no release found.')
        except Exception as e:
            self.update_result={}
            _log(f'Update check failed: {e}')
        self.update_fresh=True
        self.update_ready=True

    def _apply_update_result(self):
        if not self.update_ready or self.update_applied:
            return
        self.update_applied=True
        try:
            cache=dict(self.data.get('update_check_v2') or {})
            if self.update_fresh and self.update_result:
                # Only a successful check starts the 24h throttle; a failed
                # attempt (offline, API error) is retried next time.
                cache['last_check']=time.time()
                cache.update(self.update_result)
                self.data['update_check_v2']=cache
                try:
                    storage.save(self.data)
                except Exception:
                    pass
            elif self.update_result:
                cache.update(self.update_result)
            url=str(cache.get('url') or '')
            newer=bool(url and updates.is_newer(self.local_version,self.local_commit,str(cache.get('version') or ''),str(cache.get('commit') or '')))
            if self.update_fresh:
                _log(f'Update check: local v{self.local_version} ({self.local_commit or "?"}) vs remote v{cache.get("version") or "?"} ({cache.get("commit") or "?"}), newer={newer}')
            info=self.obj('update_info')
            if newer:
                info.text=_t('Update available: v{version}').format(version=cache['version'])
                info.isVisible=True
        except Exception:
            _report()

    def point_status(self,c):
        if c.family=='Squircle' and c.corner_style=='Circular Radius' and c.mode=='Precision':
            return _t('Support points: circular arcs and straight edges; no spline fit points.')
        return _t('Fit points: {count}.').format(count=geo.point_count(c))

    def changed(self,args):
        if self.busy: return
        self.busy=True
        try:
            self._apply_update_result()
            key=args.input.id
            if key=='preset':
                name=self.obj('preset').selectedItem.name
                if name in self.data['presets']:
                    c=geo.Settings.from_dict(self.data['presets'][name])
                    geo.validate(c)
                    self.apply(c)
            elif key=='save_preset':
                self.obj('preset_name').isVisible=self.obj('save_preset').value
                if self.obj('save_preset').value:
                    base=self.get().family+'_'
                    name=base
                    index=2
                    while name in self.data['presets']:
                        name=f'{base}{index}'
                        index+=1
                    self.obj('preset_name').value=name
                self.refresh_preview()
            elif key=='preset_name':
                pass
            elif key=='preview':
                self.refresh_preview()
            elif key=='delete_preset_now':
                self.obj('delete_preset_now').value=False
                name=self.obj('preset').selectedItem.name
                if name in self.data['presets']:
                    answer=UI.messageBox(_t('Really delete preset "{name}"?').format(name=name),_t('Delete Preset'),core.DialogButtons.YesNoButton)
                    if answer==core.DialogResults.Yes:
                        del self.data['presets'][name]
                        storage.save(self.data)
                        self.refresh_preset_lists()
                        self.status(_t('Preset deleted: {name}').format(name=name))
                    else:
                        self.status(_t('Deletion cancelled.'))
            if key=='family' or key=='corner_style':
                c=self.get()
                if c.family=='Squircle' and c.corner_style=='Circular Radius':
                    self.obj('rotation').valueOne=0
            elif key=='units':
                c=self.get()
                new=c.units
                old=self.previous_units
                if old!=new:
                    c.units=old
                    rr=c.family=='Squircle' and c.corner_style=='Circular Radius'
                    if rr:
                        r=geo.corner_radius(c)
                        if new=='absolute': self.obj('corner_absolute').value=r/10
                        else: self.obj('corner_relative').valueOne=200*r/min(c.width,c.height)
                    elif c.family!='Squircle':
                        val=geo.convert_depth(c,new)
                        if new=='absolute': self.obj('absolute').value=val/10
                        else: self.obj('relative').valueOne=max(0,min(80,val))
                    self.previous_units=new
            self.visibility()
            if key not in ('save_preset','preview','delete_preset_now'):
                self.status(self.point_status(self.get()))
        except Exception as e:
            # Restore selector on failed conversion instead of changing shape.
            if args.input.id=='units':
                for j in range(self.obj('units').listItems.count):
                    item=self.obj('units').listItems.item(j)
                    if item.name==self.previous_units: item.isSelected=True
            self.status(str(e))
        finally:
            self.busy=False

    def check(self):
        c=self.get()
        _plane(self.component,c.plane)
        geo.validate(c)
        if c.family=='Squircle' and c.corner_style=='Circular Radius':
            geo.rounded_segments(c)
        elif c.family!='Squircle' and c.units=='absolute':
            geo.actual_depth(c)
        if self.obj('save_preset').value:
            name=self.obj('preset_name').value.strip()
            if not name or name=='—' or len(name)>80:
                raise ValueError('Enter a preset name (1–80 characters).')
            if name in self.data['presets']:
                raise ValueError('That preset name already exists. Choose another name.')
        return c

    def validate(self,args):
        try:
            self._apply_update_result()
            self.check()
            args.areInputsValid=True
        except Exception as e:
            args.areInputsValid=False
            self.status(str(e))

    def refresh_preview(self,args=None):
        try:
            self._apply_update_result()
            c=self.get()
            geo.validate(c)
            if c.family=='Squircle' and c.corner_style=='Circular Radius':
                geo.rounded_segments(c)
            elif c.family!='Squircle' and c.units=='absolute':
                geo.actual_depth(c)
            if not self.obj('preview').value:
                self.status(self.point_status(c)+' '+_t('Live preview is off. Click OK to create the sketch.'))
                return
            if self.preview_sketch:
                try: self.preview_sketch.deleteMe()
                except Exception: pass
                self.preview_sketch=None
            sketch=self.component.sketches.add(_plane(self.component,c.plane))
            self.preview_sketch=sketch
            sketch.isComputeDeferred=True
            try:
                if c.family=='Squircle' and c.corner_style=='Circular Radius' and c.mode=='Precision':
                    segments=geo.rounded_segments(c)
                    first=previous=None
                    for index,seg in enumerate(segments):
                        start=previous if previous else _point(seg[0])
                        end=first if index==len(segments)-1 else _point(seg[-1])
                        if len(seg)==3:
                            curve=sketch.sketchCurves.sketchArcs.addByThreePoints(start,_point(seg[1]),end)
                        else:
                            curve=sketch.sketchCurves.sketchLines.addByTwoPoints(start,end)
                        if first is None: first=curve.startSketchPoint
                        previous=curve.endSketchPoint
                else:
                    points=geo.contour(c,preview=True)
                    collection=core.ObjectCollection.create()
                    for point in points: collection.add(_point(point))
                    spline=sketch.sketchCurves.sketchFittedSplines.add(collection)
                    spline.isClosed=True
            finally:
                sketch.isComputeDeferred=False
            self.status(self.point_status(c)+' '+_t('Live preview updated.'))
        except Exception as e:
            self.status(str(e))

    def preview(self,args):
        args.isValidResult=False
        self.refresh_preview(args)
    def execute(self,args):
        try:
            c=self.check()
            sk=_make_sketch(c,self.component,'ShapeLab – '+c.family+' – '+c.mode)
            _measurement(c,sk)
            # Persistence errors never invalidate valid CAD geometry.
            try:
                self.data['last']=c.to_dict()
                if self.obj('save_preset').value:
                    self.data['presets'][self.obj('preset_name').value.strip()]=c.to_dict()
                storage.save(self.data)
            except Exception as e:
                UI.messageBox(_t('Sketch created, but settings could not be saved: {error}').format(error=str(e)))
            _log(_t('Sketch created: {name}').format(name=sk.name))
        except Exception as e:
            args.executeFailed=True
            args.executeFailedMessage=str(e)
            _report()

    def destroy(self,args):
        if self.preview_sketch:
            try: self.preview_sketch.deleteMe()
            except Exception: pass
            self.preview_sketch=None
        if self in SESSIONS: SESSIONS.remove(self)
        self.keep.clear()

def _created(args):
    design=fusion.Design.cast(APP.activeProduct)
    if not design:
        UI.messageBox(_t('Open a Fusion design document first.'))
        return
    if not design.activeComponent:
        UI.messageBox(_t('No active component was found.'))
        return
    try:
        session=Session(args.command,design.activeComponent)
        SESSIONS.append(session)
    except Exception:
        UI.messageBox(_t('ShapeLab could not be opened.')+'\n'+traceback.format_exc())

def run(context):
    try:
        definition=UI.commandDefinitions.itemById(CMD)
        if not definition:
            definition=UI.commandDefinitions.addButtonDefinition(
                CMD,'ShapeLab',_t('Create organic and mathematical contours'),
                str(Path(__file__).parent/'resources'))
        _event(definition.commandCreated,core.CommandCreatedEventHandler,_created,HANDLERS)
        workspace=UI.workspaces.itemById(WORKSPACE)
        panel=workspace.toolbarPanels.itemById(PANEL)
        if not panel:
            raise RuntimeError(_t('Fusion Create toolbar was not found.'))
        button=panel.controls.itemById(CMD)
        if not button:
            button=panel.controls.addCommand(definition)
        button.isPromoted=True
    except Exception:
        UI.messageBox(_t('ShapeLab could not be started.')+'\n'+traceback.format_exc())

def stop(context):
    try:
        workspace=UI.workspaces.itemById(WORKSPACE)
        panel=workspace.toolbarPanels.itemById(PANEL) if workspace else None
        control=panel.controls.itemById(CMD) if panel else None
        if control: control.deleteMe()
        definition=UI.commandDefinitions.itemById(CMD)
        if definition: definition.deleteMe()
        HANDLERS.clear()
        SESSIONS.clear()
    except Exception:
        _report()
