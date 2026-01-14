from pydantic import BaseModel, Field
from typing import Optional

class CompareSchema(BaseModel):
    role: Optional[str | None] = Field(default=None, example="10038437", description="使用者員工編號, 須由前端傳入")
    Plant_1:str = Field(..., example="CCD", description="第一組資料：廠區代碼")
    Plant_2:str = Field(..., example="CTY", description="第二組資料：廠區代碼")
    LineType: Optional[str | None] = Field(default=None, example="PACKA", description="第一組資料：線別類型")
    Model: Optional[str | None] = Field(default=None, example="FDI46", description="第一組資料：機種名稱")
    QPAType: Optional[str | None] = Field(default=None, example="AP QPA", description="第一組資料：稽核類型 (QPA Type)")
    CreateTimeS: Optional[str | None] = Field(default=None, example="2020-01-01 00:00:00", description="第一組資料：建立時間起始")
    CreateTimeE: Optional[str | None] = Field(default=None, example="2021-01-01 00:00:00", description="第一組資料：建立時間結束")
    
    # VDate: Optional[str | None] = Field(default=None, example="2023-10-27", description="第一組資料：版本日期或稽核日期")
    # Site: Optional[str | None] = Field(default=None, example="1F", description="第一組資料：站點或棟別")
    # Improve_Action: Optional[str | None] = Field(default=None, example="加強培訓", description="第一組資料：改善對策")
    
