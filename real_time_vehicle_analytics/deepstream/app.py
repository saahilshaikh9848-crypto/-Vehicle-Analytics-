import os,sys,queue,threading,json
from datetime import datetime,timezone
from urllib.request import Request,urlopen
import gi
gi.require_version("Gst","1.0")
from gi.repository import Gst,GLib
import pyds

RTSP=os.getenv("RTSP_URL","rtsp://127.0.0.1:8554/traffic")
API=os.getenv("API_URL","http://127.0.0.1:8000/api/events")
LINE=float(os.getenv("LINE_X_RATIO","0.5"))
CAMERA=os.getenv("CAMERA_ID","camera-01")
CLASSES={0:"car",1:"motorcycle",2:"bus",3:"truck"}
sides={};counted=set();events=queue.Queue(1000)

def sender():
    while True:
        event=events.get()
        if event is None: break
        try:
            req=Request(API,data=json.dumps(event).encode(),headers={"Content-Type":"application/json"})
            urlopen(req,timeout=4).read()
        except Exception as exc: print("API delivery error:",exc,file=sys.stderr)
        events.task_done()

def color_label(obj):
    try:
        node=obj.classifier_meta_list
        while node:
            cm=pyds.NvDsClassifierMeta.cast(node.data); lab=cm.label_info_list
            while lab:
                li=pyds.NvDsLabelInfo.cast(lab.data)
                if li.result_label:return str(li.result_label).lower().strip()
                lab=lab.next
            node=node.next
    except Exception: pass
    return "unknown"

def probe(pad,info,data):
    buf=info.get_buffer()
    if not buf:return Gst.PadProbeReturn.OK
    batch=pyds.gst_buffer_get_nvds_batch_meta(hash(buf)); frame=batch.frame_meta_list
    while frame:
        fm=pyds.NvDsFrameMeta.cast(frame.data); line_x=(fm.source_frame_width or 1920)*LINE
        objlist=fm.obj_meta_list
        while objlist:
            obj=pyds.NvDsObjectMeta.cast(objlist.data); tid=int(obj.object_id)
            if int(obj.class_id) in CLASSES and tid != 0xFFFFFFFFFFFFFFFF:
                cx=float(obj.rect_params.left+obj.rect_params.width/2)
                side="L" if cx<line_x else "R"; prev=sides.get(tid);sides[tid]=side
                if prev and prev!=side and tid not in counted:
                    counted.add(tid)
                    payload={"vehicle_id":tid,"vehicle_type":CLASSES[int(obj.class_id)],"color":color_label(obj),
                    "direction":"left_to_right" if prev=="L" else "right_to_left",
                    "confidence":float(obj.confidence) if obj.confidence>=0 else None,
                    "camera_id":CAMERA,"event_time":datetime.now(timezone.utc).isoformat()}
                    try:events.put_nowait(payload);print("COUNT:",payload)
                    except queue.Full:print("Event queue full; dropped event",file=sys.stderr)
            objlist=objlist.next
        frame=frame.next
    return Gst.PadProbeReturn.OK

def build():
    p=Gst.Pipeline.new("vehicle-analytics")
    src=Gst.ElementFactory.make("rtspsrc","src");src.set_property("location",RTSP);src.set_property("latency",200);src.set_property("protocols",4)
    dep=Gst.ElementFactory.make("rtph264depay","depay");parse=Gst.ElementFactory.make("h264parse","parse")
    dec=Gst.ElementFactory.make("nvv4l2decoder","decoder");mux=Gst.ElementFactory.make("nvstreammux","mux")
    mux.set_property("width",1920);mux.set_property("height",1080);mux.set_property("batch-size",1)
    pg=Gst.ElementFactory.make("nvinfer","pgie");pg.set_property("config-file-path","config/pgie_config.txt")
    tr=Gst.ElementFactory.make("nvtracker","tracker");tr.set_property("ll-lib-file","/opt/nvidia/deepstream/deepstream/lib/libnvds_nvmultiobjecttracker.so")
    tr.set_property("ll-config-file","config/tracker_config.yml");tr.set_property("tracker-width",640);tr.set_property("tracker-height",384)
    sg=Gst.ElementFactory.make("nvinfer","sgie");sg.set_property("config-file-path","config/sgie_color_config.txt")
    conv=Gst.ElementFactory.make("nvvideoconvert","convert");osd=Gst.ElementFactory.make("nvdsosd","osd")
    sink=Gst.ElementFactory.make("fakesink","sink");sink.set_property("sync",False)
    els=[src,dep,parse,dec,mux,pg,tr,sg,conv,osd,sink]
    if any(x is None for x in els):raise RuntimeError("A required GStreamer/DeepStream element is missing")
    for x in els:p.add(x)
    if not dep.link(parse) or not parse.link(dec):raise RuntimeError("Could not link decoder chain")
    pad=mux.request_pad_simple("sink_0")
    if dec.get_static_pad("src").link(pad)!=Gst.PadLinkReturn.OK:raise RuntimeError("Could not link decoder to mux")
    for a,b in zip([mux,pg,tr,sg,conv,osd],[pg,tr,sg,conv,osd,sink]):
        if not a.link(b):raise RuntimeError("Could not link pipeline elements")
    def added(element,newpad):
        caps=newpad.get_current_caps() or newpad.query_caps(None);desc=caps.to_string() if caps else ""
        if "video" in desc and "H264" in desc and not dep.get_static_pad("sink").is_linked():newpad.link(dep.get_static_pad("sink"))
    src.connect("pad-added",added)
    osd.get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER,probe,None)
    return p

def main():
    threading.Thread(target=sender,daemon=True).start();Gst.init(None);pipeline=build();loop=GLib.MainLoop()
    bus=pipeline.get_bus();bus.add_signal_watch()
    def msg(bus,message,loop):
        if message.type==Gst.MessageType.ERROR:
            err,debug=message.parse_error();print(err,debug,file=sys.stderr);loop.quit()
        elif message.type==Gst.MessageType.EOS:loop.quit()
    bus.connect("message",msg,loop);print("Reading",RTSP);pipeline.set_state(Gst.State.PLAYING)
    try:loop.run()
    except KeyboardInterrupt:pass
    finally:pipeline.set_state(Gst.State.NULL);events.put(None)
if __name__=="__main__":main()
