*** Settings ***
Documentation     Acceptance tests for the live mira-lite API on AWS.
Library           Collections
Library           OperatingSystem
Library           String
Library           RequestsLibrary


*** Variables ***
${TIMEOUT}        30


*** Test Cases ***
Health Endpoint Returns 200
    [Documentation]    The open health check answers without a token.
    ${base}=    Get Base Url
    Create Session    mira    ${base}    timeout=${TIMEOUT}    verify=${TRUE}
    ${response}=    GET On Session    mira    /health
    Status Should Be    200    ${response}

Translate Without Token Is Rejected
    [Documentation]    No x-api-key header gives 401.
    ${payload}=    Create Dictionary    text=Good morning    target_language=Finnish
    Call Translate    ${payload}    auth=none    expected_status=401

Translate With Wrong Token Is Rejected
    [Documentation]    A wrong x-api-key gives 401.
    ${payload}=    Create Dictionary    text=Good morning    target_language=Finnish
    Call Translate    ${payload}    auth=wrong    expected_status=401

Blank Text Is Rejected With 422
    [Documentation]    Validation fails before any call to OpenAI is made.
    ${payload}=    Create Dictionary    text=${SPACE}${SPACE}${SPACE}    target_language=Finnish
    Call Translate    ${payload}    auth=valid    expected_status=422

Valid Request Returns A Finnish Translation
    [Documentation]    One real call through API Gateway, Lambda and OpenAI.
    ${payload}=    Create Dictionary    text=Good morning    target_language=Finnish
    ${response}=    Call Translate    ${payload}    auth=valid    expected_status=200
    ${body}=    Set Variable    ${response.json()}
    Should Contain    ${body}[translation]    uomenta
    Should Not Be Empty    ${body}[model]
    Should Not Be Empty    ${body}[request_id]
    Should Be True    ${body}[latency_ms] > 0
    Should Be True    ${body}[usage][input_tokens] > 0
    Should Be True    ${body}[usage][output_tokens] > 0


*** Keywords ***
Get Base Url
    [Documentation]    Read the API address from the MIRA_BASE_URL environment variable.
    ${url}=    Get Environment Variable    MIRA_BASE_URL
    ${url}=    Strip String    ${url}    mode=right    characters=/
    RETURN    ${url}

Call Translate
    [Documentation]    POST to /translate. auth is none, wrong or valid. Logging is switched off
    ...    while the token is handled, so it never reaches log.html.
    [Arguments]    ${payload}    ${auth}    ${expected_status}
    ${base}=    Get Base Url
    ${old_level}=    Set Log Level    NONE
    TRY
        ${headers}=    Create Dictionary
        IF    $auth == 'valid'
            ${token}=    Get Environment Variable    MIRA_API_TOKEN
            Set To Dictionary    ${headers}    x-api-key=${token}
        ELSE IF    $auth == 'wrong'
            Set To Dictionary    ${headers}    x-api-key=this-is-not-the-token
        END
            ${response}=    POST    ${base}/translate    json=${payload}    headers=${headers}
        ...    expected_status=any    timeout=${TIMEOUT}    verify=${TRUE}
    FINALLY
        Set Log Level    ${old_level}
    END
    Status Should Be    ${expected_status}    ${response}
    RETURN    ${response}