"""可选：指定编码下的文本片段token数。与完整API请求计量不同。

主线Notebook不依赖此脚本。用户若要试，可在Python3.11内核对应环境
单独安装tiktoken。首次加载编码表可能联网；失败明确报错，不静默退回字符数。
cl100k_base只是命名编码示例，不宣称适配当前所有模型。
"""
def main():
    try:
        import tiktoken
    except ImportError:
        print('可选依赖tiktoken未安装；主线实验不受影响。')
        print('如需运行：在对应Python3.11环境中安装tiktoken，再执行本文件。')
        return
    try:
        encoding=tiktoken.get_encoding('cl100k_base')
        for text in ['draft only','只生成草稿，不发送。','金额：64700分']:
            print({'text':text,'encoding':encoding.name,'text_fragment_tokens':len(encoding.encode(text))})
        print('以上只数文本片段；完整请求还需目标接口的协议/工具/多模态计量。')
    except Exception as error:
        raise RuntimeError('指定编码加载或计数失败；未用字符数代替token，请检查编码缓存与联网条件。') from error

if __name__=='__main__':main()
