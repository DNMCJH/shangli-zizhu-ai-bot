# 微信 Token 签名验证
import hashlib
from config import WECHAT_TOKEN


def check_signature(signature, timestamp, nonce):
    """
    验证微信服务器推送的签名是否有效
    
    Args:
        signature: 微信加密签名
        timestamp: 时间戳
        nonce: 随机数
        
    Returns:
        bool: 签名是否有效
    """
    params = [WECHAT_TOKEN, timestamp, nonce]
    params.sort()
    tmp_str = "".join(params)
    tmp_str = hashlib.sha1(tmp_str.encode("utf-8")).hexdigest()
    return tmp_str == signature
