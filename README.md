<<<<<<< HEAD
git add .
git commit -m "update"
git push
=======
#git提交仓库命令行
git add .
git commit -m "update"
git push origin main

#启动python模块推理服务
#1.Ctrl+Shift+P ：Python选择解释器，选择newsrec环境
#2.配环境
& "D:\Downloads\Anaconda3\shell\condabin\conda-hook.ps1"
conda activate D:\Downloads\Anaconda_envs\envs\newsrec
python --version                    #检查是否是3.10版本
cd D:\Downloads\news-system\recommend-service

$env:TOKENIZER_DIR="D:\__no_tokenizer_dir__"       #直接在线加载 distilbert-base-uncased 的 tokenizer
$env:BERT_MODEL_NAME="distilbert-base-uncased"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING="1"

uvicorn app.main:app --host 0.0.0.0 --port 8001    #启动python服务
>>>>>>> f9a0b9eec761a445c8044697a357bc8e7bc0164e
