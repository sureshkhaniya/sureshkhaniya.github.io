"""Expanded synthetic forecasting comparison; Python counterparts of the original R research."""
import json, sys, warnings
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import boxcox, inv_boxcox
from statsmodels.tsa.exponential_smoothing.ets import ETSModel
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.stattools import acf, pacf
from statsmodels.stats.diagnostic import acorr_ljungbox
from sklearn.linear_model import Ridge, Lasso
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor

CAT={}
def add(key,label,family,description,formula,reference,original=False):
    CAT[key]=dict(label=label,family=family,description=description,formula=formula,reference=reference,original=original)
F="https://otexts.com/fpp3/"
for key,label,desc,formula in [
 ("mean","Mean","Average all available observations.","yhat = mean(y)"),
 ("naive","Naive","Repeat the latest observation.","yhat = y[T]"),
 ("seasonal_naive","Seasonal naive","Repeat the last complete seasonal cycle.","yhat[T+h] = y[T-m+1+(h-1) mod m]"),
 ("drift","Drift","Extrapolate the average historical change.","yhat[T+h] = y[T]+h(y[T]-y[1])/(T-1)")]:
    add(key,label,"Baselines",desc,formula,F+"simple-methods.html")
for key,label,desc,formula in [
 ("reg1","REG1 | Linear regression","Ordinary least squares with a time trend.","y = b0 + b1*t + e"),
 ("reg2","REG2 | Seasonal TSLM","Linear trend and seasonal indicator variables.","y = b0 + b1*t + sum(g[j]*D[j]) + e"),
 ("reg3","REG3 | Log TSLM","Trend and seasonality on the logarithmic scale.","log(y) = X*b + e"),
 ("reg4","REG4 | Box-Cox TSLM","Training-only Guerrero-style transformation and seasonal regression.","g_lambda(y) = X*b + e")]:
    add(key,label,"Regression",desc,formula,F+"regression.html",True)
add("poly","Polynomial regression","Regression","Quadratic trend with seasonal indicators; may extrapolate poorly.","y = b0 + b1*t + b2*t^2 + seasonal + e",F+"regression.html")
for key,label,desc in [
 ("ets1","ETS1 | ETS(A,A,A)","Additive error, trend and seasonality."),
 ("ets2","ETS2 | ETS(M,A,M)","Multiplicative error and seasonality; additive trend."),
 ("ets3","ETS3 | ETS(M,Ad,M)","Multiplicative error and seasonality; damped additive trend."),
 ("ets4","ETS4 | Log ETS(A,A,A)","Additive ETS fitted on log values."),
 ("ets5","ETS5 | Automatic ETS","Bounded AICc search over candidate ETS structures.")]:
    add(key,label,"Smoothing",desc,"Additive example: yhat = level + trend + season",F+"ets.html",True)
for key,label,desc in [
 ("ses","SES | ETS(A,N,N)","Level only; no trend or seasonality."),
 ("holt","Holt linear trend","Level and additive trend."),
 ("damped","Damped Holt","Moderates long-horizon trend extrapolation."),
 ("hw_add","Holt-Winters additive","Additive-error ETS with additive seasonality; same structure as ETS1."),
 ("hw_mul","Holt-Winters multiplicative","Additive-error ETS with proportional seasonal factors.")]:
    add(key,label,"Smoothing",desc,"SES example: l[t] = alpha*y[t] + (1-alpha)*l[t-1]",F+"expsmooth.html")
for key,label,desc in [
 ("arima1","ARIMA1 | Box-Cox airline","Box-Cox ARIMA(0,1,1)(0,1,1)m."),
 ("arima2","ARIMA2 | Box-Cox AR","Box-Cox ARIMA(1,1,0)(0,1,1)m."),
 ("arima3","ARIMA3 | Box-Cox ARMA","Box-Cox ARIMA(1,1,1)(0,1,1)m."),
 ("arima4","ARIMA4 | Auto Box-Cox","Bounded AICc seasonal order search on Box-Cox values."),
 ("arima5","ARIMA5 | Log airline","Log ARIMA(0,1,1)(0,1,1)m."),
 ("arima6","ARIMA6 | Auto log","Bounded AICc seasonal order search on log values.")]:
    add(key,label,"ARIMA",desc,"phi(B)*Phi(B^m)*(1-B)^d*(1-B^m)^D*y = theta(B)*Theta(B^m)*e",F+"seasonal-arima.html",True)
for key,label,desc in [
 ("ar","AR(1)","Models dependence on the previous observation."),
 ("ma","MA(1)","Models dependence on the previous innovation."),
 ("arma","ARMA(1,1)","Combines autoregression and moving average."),
 ("arima","ARIMA(1,1,1)","Non-seasonal ARIMA with one ordinary difference."),
 ("sarima","SARIMA(1,1,0)(0,1,1)m","Ordinary and seasonal differences with seasonal MA."),
 ("auto_arima","Automatic ARIMA","Bounded training-only AICc search.")]:
    add(key,label,"ARIMA",desc,"phi(B)*(1-B)^d*y = theta(B)*e",F+"arima.html")
for i,desc in enumerate(["Trend and seasonal indicators; stationary ARMA errors.","Seasonal indicators with ARIMA errors.","Fourier K=2 with ARIMA errors.","Fourier K=4 with ARIMA errors.","Fourier K=6 with ARIMA errors."],1):
    add("dreg"+str(i),"DREG"+str(i)+" | "+desc.split(";")[0].split(" with")[0].rstrip("."),"Dynamic regression",desc+" Quarterly harmonics are capped at Nyquist.","log(y) = X*b + eta; eta follows ARIMA",F+"dynamic.html",True)
for key,label,desc in [("stl_ets","STL + ETS","Robust STL, Holt forecast of adjusted series, then restore seasonal factors."),("stl_arima","STL + ARIMA","Robust STL, ARIMA forecast of adjusted series, then restore seasonal factors.")]:
    add(key,label,"Decomposition",desc,"y = T + S + R",F+"forecasting-decomposition.html")
for key,label,desc in [("ridge","Ridge regression","L2 regularized lag regression."),("lasso","Lasso regression","L1 regularized lag regression."),("random_forest","Random forest","Average shallow regression trees."),("gradient_boosting","Gradient boosting","Sequential shallow trees learn errors."),("xgboost","XGBoost","Regularized gradient-boosted regression trees.")]:
    add(key,label,"Machine learning",desc,"yhat = f(lags, rolling mean, time, seasonal phase)","https://scikit-learn.org/stable/auto_examples/applications/plot_time_series_lagged_features.html" if key!="xgboost" else "https://xgboost.readthedocs.io/")
for key,label in [("lstm","LSTM"),("gru","GRU")]:
    add(key,label,"Deep learning","Experimental recurrent network with fixed seed and small hidden layer. Short series limit reliability.","h[t] = recurrent_cell(x[t],h[t-1])","https://docs.pytorch.org/docs/stable/nn.html")

def trans(y,mode,m):
    if mode=="raw":return y,lambda x:x
    if min(y)<=0:raise ValueError("Positive observations required")
    if mode=="log":return np.log(y),np.exp
    b=y[-(len(y)//m)*m:].reshape(-1,m);means=b.mean(1);sd=b.std(1,ddof=1)
    def objective(l):
        q=sd/means**(1-l);return q.std(ddof=1)/max(q.mean(),1e-12)
    lam=minimize_scalar(objective,bounds=(-1,2),method="bounded").x
    return boxcox(y,lam),lambda x:inv_boxcox(x,lam)

def design(t,m,kind):
    t=np.asarray(t,float);cols=[np.ones(len(t))]
    if kind in ("trend","season","poly"):cols.append(t)
    if kind=="poly":cols.append(t*t)
    if kind in ("season","indicators","poly"):cols.extend((t%m==j).astype(float) for j in range(1,m))
    if isinstance(kind,int):
        for k in range(1,min(kind,m//2)+1):
            if 2*k!=m:cols.append(np.sin(2*np.pi*k*t/m))
            cols.append(np.cos(2*np.pi*k*t/m))
    return np.column_stack(cols)

def aicc(f):
    k=len(f.params);n=f.nobs
    return f.aic+2*k*(k+1)/(n-k-1) if n>k+1 else float("inf")

def arfit(y,m,h,orders,X=None,Z=None,constant=False):
    fits=[]
    for order,season in orders:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                f=SARIMAX(y,exog=X,order=order,seasonal_order=(*season,m) if any(season) else (0,0,0,0),trend="c" if constant and not order[1] and not season[1] else "n").fit(disp=False,maxiter=100)
            if not f.mle_retvals.get("converged",False):continue
            p=np.asarray(f.forecast(h,exog=Z))
            if np.isfinite(p).all():fits.append((aicc(f),p,str(order)+" x "+str(season)))
        except Exception:pass
    if not fits:raise RuntimeError("No converged ARIMA candidate")
    return min(fits,key=lambda f:f[0])[1:]

E={"ets1":("add","add",False,"add"),"ets2":("mul","add",False,"mul"),"ets3":("mul","add",True,"mul"),"ets4":("add","add",False,"add"),"ses":("add",None,False,None),"holt":("add","add",False,None),"damped":("add","add",True,None),"hw_add":("add","add",False,"add"),"hw_mul":("add","add",False,"mul")}
def etsfit(y,m,h,specs):
    fits=[]
    for error,trend,damped,season in specs:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                f=ETSModel(y,error=error,trend=trend,damped_trend=damped,seasonal=season,seasonal_periods=m if season else None).fit(disp=False,maxiter=400)
            if not f.mle_retvals.get("converged",False):continue
            p=np.asarray(f.forecast(h))
            if np.isfinite(p).all():fits.append((aicc(f),p,str((error,trend,damped,season))))
        except Exception:pass
    if not fits:raise RuntimeError("No converged ETS candidate")
    return min(fits,key=lambda f:f[0])[1:]

def feats(y,m):
    t=len(y);return [y[-1],y[-m],np.mean(y[-m:]),t,np.sin(2*np.pi*t/m),np.cos(2*np.pi*t/m)]

def mlfit(y,m,h,key):
    if key in ("lstm","gru"):
        import torch
        from torch import nn
        torch.set_num_threads(1);torch.manual_seed(42)
        mu=y.mean();sd=max(y.std(),1e-8);z=(y-mu)/sd
        X=torch.tensor(np.array([z[t-m:t] for t in range(m,len(z))]),dtype=torch.float32).unsqueeze(-1)
        Y=torch.tensor(z[m:],dtype=torch.float32).unsqueeze(-1)
        class Net(nn.Module):
            def __init__(self):
                super().__init__();self.r=(nn.LSTM if key=="lstm" else nn.GRU)(1,8,batch_first=True);self.o=nn.Linear(8,1)
            def forward(self,x):return self.o(self.r(x)[0][:,-1])
        f=Net();opt=torch.optim.Adam(f.parameters(),lr=.015)
        for _ in range(90):
            opt.zero_grad();loss=nn.functional.mse_loss(f(X),Y);loss.backward();opt.step()
        history=z.tolist();pred=[]
        with torch.no_grad():
            for _ in range(h):
                v=float(f(torch.tensor(history[-m:],dtype=torch.float32).reshape(1,m,1)).item());history.append(v);pred.append(v*sd+mu)
        return np.array(pred),"8 hidden units, 90 epochs, seed 42"
    if key=="xgboost":
        from xgboost import XGBRegressor
        f=XGBRegressor(n_estimators=80,max_depth=2,learning_rate=.08,n_jobs=1,random_state=42,verbosity=0)
    else:
        f={"ridge":lambda:make_pipeline(StandardScaler(),Ridge(alpha=1)),"lasso":lambda:make_pipeline(StandardScaler(),Lasso(alpha=.05,max_iter=5000)),"random_forest":lambda:RandomForestRegressor(n_estimators=100,max_depth=4,min_samples_leaf=2,random_state=42,n_jobs=1),"gradient_boosting":lambda:GradientBoostingRegressor(n_estimators=80,max_depth=2,random_state=42)}[key]()
    f.fit(np.array([feats(y[:t],m) for t in range(m,len(y))]),y[m:]);history=y.tolist();pred=[]
    for _ in range(h):
        v=float(f.predict([feats(history,m)])[0]);pred.append(v);history.append(v)
    return np.array(pred),"Fixed hyperparameters; recursive lag features"

AUTO=[((0,1,1),(0,1,1)),((1,1,0),(0,1,1)),((1,1,1),(0,1,1)),((2,0,0),(0,1,1))]
def predict(y,m,h,key):
    y=np.asarray(y,float);t=np.arange(len(y));future=np.arange(len(y),len(y)+h)
    if key=="mean":return np.repeat(y.mean(),h),"Mean"
    if key=="naive":return np.repeat(y[-1],h),"Last value"
    if key=="seasonal_naive":return np.resize(y[-m:],h),"Seasonal repeat"
    if key=="drift":return y[-1]+np.arange(1,h+1)*(y[-1]-y[0])/(len(y)-1),"Drift"
    if key.startswith("reg") or key=="poly":
        mode={"reg3":"log","reg4":"box"}.get(key,"raw");z,inv=trans(y,mode,m);kind={"reg1":"trend","poly":"poly"}.get(key,"season")
        coef=np.linalg.lstsq(design(t,m,kind),z,rcond=None)[0];return inv(design(future,m,kind)@coef),"OLS "+mode+"; coefficients "+str(coef.round(5).tolist())
    if key in E or key=="ets5":
        z,inv=trans(y,"log" if key=="ets4" else "raw",m);specs=[E[key]] if key in E else [E[k] for k in ("ets1","ets2","ets3","ses","holt","damped")]
        p,detail=etsfit(z,m,h,specs);return inv(p),detail
    if key in ("arima1","arima2","arima3","arima4","arima5","arima6"):
        z,inv=trans(y,"box" if key in ("arima1","arima2","arima3","arima4") else "log",m)
        orders={"arima1":[AUTO[0]],"arima2":[AUTO[1]],"arima3":[AUTO[2]],"arima5":[AUTO[0]]}.get(key,AUTO)
        p,detail=arfit(z,m,h,orders,constant=True);return inv(p),detail
    if key in ("ar","ma","arma","arima","sarima","auto_arima"):
        orders={"ar":[((1,0,0),(0,0,0))],"ma":[((0,0,1),(0,0,0))],"arma":[((1,0,1),(0,0,0))],"arima":[((1,1,1),(0,0,0))],"sarima":[AUTO[1]],"auto_arima":AUTO+[((1,1,1),(0,0,0))]}[key]
        return arfit(y,m,h,orders,constant=True)
    if key.startswith("dreg"):
        i=int(key[-1]);kind={1:"season",2:"indicators",3:2,4:4,5:6}[i];X=design(t,m,kind);Z=design(future,m,kind)
        orders=[((2,0,0),(0,0,0)),((1,0,0),(0,0,0)),((1,0,1),(0,0,0))] if i==1 else [((1,1,0),(0,0,0)),((0,1,1),(0,0,0)),((1,1,1),(0,0,0))]
        if i!=1:X=X[:,1:];Z=Z[:,1:]
        p,detail=arfit(np.log(y),m,h,orders,X,Z);return np.exp(p),detail
    if key.startswith("stl_"):
        st=STL(y,period=m,robust=True).fit();z=y-st.seasonal
        p,detail=etsfit(z,m,h,[E["holt"]]) if key=="stl_ets" else arfit(z,m,h,[((1,1,1),(0,0,0)),((1,1,0),(0,0,0))])
        return p+np.resize(st.seasonal[-m:],h),detail
    return mlfit(y,m,h,key)

def metrics(a,p,scale):
    a=np.asarray(a);e=a-np.asarray(p)
    return dict(mae=float(np.mean(abs(e))),rmse=float(np.sqrt(np.mean(e**2))),mape=float(np.mean(abs(e/a))*100) if np.all(a!=0) else None,mase=float(np.mean(abs(e))/scale) if scale>0 else None)

def evaluate(y,m):
    y=np.asarray(y,float);dev=y[:-m];actual=y[-m:];origins=list(range(3*m,len(dev)-m+1,m));out=[]
    for key,meta in CAT.items():
        r=dict(id=key,**meta);aa=[];pp=[];scales=[]
        try:
            for o in origins:
                p,_=predict(dev[:o],m,m,key);p=np.asarray(p)
                if len(p)!=m or not np.isfinite(p).all():raise ValueError("Invalid forecast")
                aa.extend(dev[o:o+m]);pp.extend(p);scales.extend([np.mean(abs(dev[m:o]-dev[:o-m]))]*m)
            scale=float(np.mean(abs(dev[m:]-dev[:-m])));p,detail=predict(dev,m,m,key);future,_=predict(y,m,m,key);p=np.asarray(p);future=np.asarray(future)
            if not np.isfinite(np.r_[p,future]).all():raise ValueError("Nonfinite final forecast")
            err=np.asarray(aa)-np.asarray(pp);lo,hi=np.quantile(err,[.1,.9]);v=metrics(aa,pp,scale)
            v["mase"]=float(np.mean(abs(err)/np.asarray(scales))) if min(scales)>0 else None
            lag=max(1,min(m,len(err)//5));ac=acf(err,nlags=lag,fft=False);pc=pacf(err,nlags=lag,method="ywm")
            lb=float(acorr_ljungbox(err,lags=[lag],return_df=True)["lb_pvalue"].iloc[0]) if np.std(err)>1e-12 else None
            r.update(status="computed",validation=v,holdout=metrics(actual,p,scale),prediction=p.tolist(),future=future.tolist(),lower=(p+lo).tolist(),upper=(p+hi).tolist(),future_lower=(future+lo).tolist(),future_upper=(future+hi).tolist(),coverage=float(np.mean((actual>=p+lo)&(actual<=p+hi))),errors=err.tolist(),acf=ac.tolist(),pacf=pc.tolist(),ljung_box=lb,lag=lag,detail=detail)
            json.dumps(r,allow_nan=False)
        except Exception as e:r=dict(id=key,**meta,status="failed",error=str(e)[:300])
        print(key,r["status"],r.get("error",""),flush=True);out.append(r)
    return dict(period=m,folds=len(origins),models=out,actual=actual.tolist(),method="Same expanding windows for every model. Python counterparts, bounded automatic searches, inverse transforms without mean bias adjustment. Synthetic data only. Empirical pooled validation errors; no guaranteed coverage. Holdout revisited during development.")

if __name__=="__main__":
    m=int(sys.argv[1]);n=m*12
    # Identical deterministic synthetic formula to the existing public demonstration.
    y=np.array([round((180 if m==4 else 160)+(1.5 if m==4 else 1.6)*t+(18 if m==4 else 25)*np.sin(2*np.pi*t/m)+3*np.sin(t*1.73),4) for t in range(n)])
    result=evaluate(y,m)
    result["values"]=y.tolist()
    Path(sys.argv[2]).write_text(json.dumps(result,allow_nan=False,separators=(",",":")),encoding="utf-8")
