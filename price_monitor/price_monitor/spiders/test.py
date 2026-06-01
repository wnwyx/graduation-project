from twisted.internet import reactor
print(f"线程池大小: {reactor.getThreadPool().max}")