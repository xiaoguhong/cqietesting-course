import jenkins.model.Jenkins
import hudson.security.SecurityRealm
import hudson.security.AuthorizationStrategy
import org.jenkinsci.plugins.workflow.job.WorkflowJob
import org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition

// 实训内网免登录，便于答辩现场直接展示 Pipeline
Jenkins.instance.setSecurityRealm(SecurityRealm.NO_AUTHENTICATION)
Jenkins.instance.setAuthorizationStrategy(AuthorizationStrategy.UNSECURED)
Jenkins.instance.save()

def jobName = 'ruoyi-cicd'
def jenkinsfile = new File('/workspace/deploy-ruoyi/Jenkinsfile')
if (!jenkinsfile.exists()) {
    println "[bootstrap] Jenkinsfile not found: ${jenkinsfile}"
    return
}
def scriptText = jenkinsfile.text
def job = Jenkins.instance.getItemByFullName(jobName)
if (job == null) {
    def pipeline = Jenkins.instance.createProject(WorkflowJob, jobName)
    pipeline.setDefinition(new CpsFlowDefinition(scriptText, true))
    pipeline.save()
    println "[bootstrap] created Pipeline job: ${jobName}"
} else if (job instanceof WorkflowJob) {
    job.setDefinition(new CpsFlowDefinition(scriptText, true))
    job.save()
    println "[bootstrap] updated Pipeline job: ${jobName}"
}
