import gi,sys,json,time

gi.require_version('Atspi','2.0')
from gi.repository import Atspi

def app():
 root=Atspi.get_desktop(0)
 return next(root.get_child_at_index(i) for i in range(root.get_child_count()) if root.get_child_at_index(i).get_name()=='acier-corten-desktop')
def nodes(node=None,depth=0):
 node=node or app()
 yield node
 if depth<25:
  for i in range(node.get_child_count()):
   try: yield from nodes(node.get_child_at_index(i),depth+1)
   except Exception: pass
def find(name):
 return next(n for n in nodes() if n.get_name()==name)
def click(name):
 n=find(name);print('click',repr(name),n.get_action_iface().do_action(0))
if __name__=='__main__':
 if len(sys.argv)>1:click(sys.argv[1]);time.sleep(.3)
 for n in nodes():
  name=n.get_name()
  if name:print(n.get_role_name(),repr(name))
