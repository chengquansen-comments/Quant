from get485 import root,get,links
if __name__=="__main__":
    for k in ["ncprofat","ncprofatw"]:
        for n,u in links(k).items():
            print(k,n,flush=True)
            if "qvqd" in n.lower() or "first_second" in n.lower():
                b=get(u,root/n)
                print(len(b or []),flush=True)
