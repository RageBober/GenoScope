import React, { useState, useEffect, useCallback } from 'react';
import {
  Box,
  Typography,
  Paper,
  Grid,
  Card,
  CardContent,
  Chip,
  LinearProgress,
  Alert,
  Button,
  Table,
  TableBody,
  TableCell,
  TableRow,
  Divider,
  Skeleton,
} from '@mui/material';
import { useParams, useNavigate } from 'react-router-dom';
import {
  CheckCircle,
  Clock,
  AlertCircle,
  PlayCircle,
  RefreshCw,
  XCircle,
  ArrowLeft,
  Download,
} from 'lucide-react';
import { jobsAPI } from '../services/api';

interface Job {
  id: number;
  job_type: string;
  status: string;
  progress: number;
  current_step: string | null;
  result_path: string | null;
  result_data: Record<string, unknown> | null;
  error_message: string | null;
  sample_id: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

const Results: React.FC = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchJob = useCallback(async () => {
    if (!id) return;
    try {
      const data = await jobsAPI.getJob(id);
      setJob(data);
      setError(null);
    } catch (err: unknown) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to load job';
      setError(errorMessage);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchJob();
  }, [fetchJob]);

  // Polling for running jobs
  useEffect(() => {
    if (job?.status === 'running' || job?.status === 'queued' || job?.status === 'pending') {
      const interval = setInterval(fetchJob, 3000);
      return () => clearInterval(interval);
    }
  }, [job?.status, fetchJob]);

  const handleRetry = async () => {
    if (!id) return;
    try {
      await jobsAPI.retryJob(id);
      fetchJob();
    } catch (err: unknown) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to retry job';
      setError(errorMessage);
    }
  };

  const handleCancel = async () => {
    if (!id) return;
    try {
      await jobsAPI.cancelJob(id);
      fetchJob();
    } catch (err: unknown) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to cancel job';
      setError(errorMessage);
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle size={20} color="#10B981" />;
      case 'running':
        return <PlayCircle size={20} color="#3B82F6" />;
      case 'queued':
      case 'pending':
        return <Clock size={20} color="#F59E0B" />;
      case 'failed':
        return <AlertCircle size={20} color="#EF4444" />;
      case 'cancelled':
        return <XCircle size={20} color="#6B7280" />;
      default:
        return <Clock size={20} />;
    }
  };

  const getStatusColor = (status: string): 'success' | 'primary' | 'warning' | 'error' | 'default' => {
    switch (status) {
      case 'completed':
        return 'success';
      case 'running':
        return 'primary';
      case 'queued':
      case 'pending':
        return 'warning';
      case 'failed':
        return 'error';
      default:
        return 'default';
    }
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return '-';
    return new Date(dateStr).toLocaleString();
  };

  const formatDuration = (startedAt: string | null, completedAt: string | null) => {
    if (!startedAt) return '-';
    const start = new Date(startedAt).getTime();
    const end = completedAt ? new Date(completedAt).getTime() : Date.now();
    const diffMs = end - start;
    const diffMins = Math.floor(diffMs / 60000);
    const diffSecs = Math.floor((diffMs % 60000) / 1000);
    if (diffMins > 60) {
      const hours = Math.floor(diffMins / 60);
      const mins = diffMins % 60;
      return `${hours}h ${mins}m`;
    }
    return `${diffMins}m ${diffSecs}s`;
  };

  if (loading) {
    return (
      <Box>
        <Skeleton variant="text" width={300} height={40} />
        <Skeleton variant="rectangular" height={200} sx={{ mt: 2 }} />
      </Box>
    );
  }

  if (error) {
    return (
      <Box>
        <Button startIcon={<ArrowLeft />} onClick={() => navigate('/dashboard')} sx={{ mb: 2 }}>
          Back to Dashboard
        </Button>
        <Alert severity="error">{error}</Alert>
      </Box>
    );
  }

  if (!job) {
    return (
      <Box>
        <Button startIcon={<ArrowLeft />} onClick={() => navigate('/dashboard')} sx={{ mb: 2 }}>
          Back to Dashboard
        </Button>
        <Alert severity="warning">Job not found</Alert>
      </Box>
    );
  }

  const resultData = job.result_data as Record<string, unknown> | null;

  return (
    <Box>
      {/* Header */}
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
          <Button startIcon={<ArrowLeft />} onClick={() => navigate('/dashboard')} variant="outlined">
            Back
          </Button>
          <Typography variant="h4" sx={{ fontWeight: 700 }}>
            Job #{job.id}
          </Typography>
        </Box>
        <Box sx={{ display: 'flex', gap: 1 }}>
          {job.status === 'failed' && (
            <Button startIcon={<RefreshCw size={18} />} onClick={handleRetry} variant="contained" color="primary">
              Retry
            </Button>
          )}
          {['running', 'queued', 'pending'].includes(job.status) && (
            <Button startIcon={<XCircle size={18} />} onClick={handleCancel} variant="outlined" color="error">
              Cancel
            </Button>
          )}
        </Box>
      </Box>

      {/* Status Card */}
      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Grid container spacing={3}>
            <Grid item xs={12} sm={6} md={3}>
              <Typography color="text.secondary" variant="body2">
                Status
              </Typography>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 0.5 }}>
                {getStatusIcon(job.status)}
                <Chip label={job.status.toUpperCase()} color={getStatusColor(job.status)} size="small" />
              </Box>
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <Typography color="text.secondary" variant="body2">
                Job Type
              </Typography>
              <Typography variant="h6" sx={{ textTransform: 'capitalize' }}>
                {job.job_type.replace('_', ' ')}
              </Typography>
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <Typography color="text.secondary" variant="body2">
                Sample ID
              </Typography>
              <Typography variant="h6">{job.sample_id}</Typography>
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <Typography color="text.secondary" variant="body2">
                Duration
              </Typography>
              <Typography variant="h6">{formatDuration(job.started_at, job.completed_at)}</Typography>
            </Grid>
          </Grid>

          {/* Progress Bar for Running Jobs */}
          {(job.status === 'running' || job.status === 'queued' || job.status === 'pending') && (
            <Box sx={{ mt: 3 }}>
              <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
                <Typography variant="body2" color="text.secondary">
                  {job.current_step || 'Waiting to start...'}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {job.progress}%
                </Typography>
              </Box>
              <LinearProgress
                variant={job.status === 'running' ? 'determinate' : 'indeterminate'}
                value={job.progress}
                sx={{ height: 8, borderRadius: 4 }}
              />
            </Box>
          )}

          {/* Error Message */}
          {job.status === 'failed' && job.error_message && (
            <Alert severity="error" sx={{ mt: 2 }}>
              <Typography variant="subtitle2">Error:</Typography>
              <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap', fontFamily: 'monospace' }}>
                {job.error_message}
              </Typography>
            </Alert>
          )}
        </CardContent>
      </Card>

      {/* Timestamps */}
      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Typography variant="h6" sx={{ mb: 2 }}>
            Timeline
          </Typography>
          <Grid container spacing={2}>
            <Grid item xs={12} sm={4}>
              <Typography color="text.secondary" variant="body2">
                Created
              </Typography>
              <Typography variant="body1">{formatDate(job.created_at)}</Typography>
            </Grid>
            <Grid item xs={12} sm={4}>
              <Typography color="text.secondary" variant="body2">
                Started
              </Typography>
              <Typography variant="body1">{formatDate(job.started_at)}</Typography>
            </Grid>
            <Grid item xs={12} sm={4}>
              <Typography color="text.secondary" variant="body2">
                Completed
              </Typography>
              <Typography variant="body1">{formatDate(job.completed_at)}</Typography>
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {/* Results Section */}
      {job.status === 'completed' && resultData && (
        // @ts-expect-error MUI Paper accepts multiple children at runtime
        <Paper sx={{ p: 3 }}>
          <Typography variant="h6" sx={{ mb: 2 }}>
            Results
          </Typography>

          {/* QC Stats */}
          {resultData.qc_stats && (
            <Box sx={{ mb: 3 }}>
              <Typography variant="subtitle1" sx={{ fontWeight: 600, mb: 1 }}>
                Quality Control Statistics
              </Typography>
              <Divider sx={{ mb: 2 }} />
              <Grid container spacing={2}>
                {Object.entries((resultData.qc_stats as Record<string, unknown>).r1 || resultData.qc_stats || {}).map(
                  ([key, value]) => (
                    <Grid item xs={6} sm={4} md={3} key={key}>
                      <Paper variant="outlined" sx={{ p: 2 }}>
                        <Typography color="text.secondary" variant="caption" sx={{ textTransform: 'capitalize' }}>
                          {key.replace(/_/g, ' ')}
                        </Typography>
                        <Typography variant="h6">
                          {typeof value === 'number' ? value.toLocaleString() : String(value)}
                        </Typography>
                      </Paper>
                    </Grid>
                  )
                )}
              </Grid>
            </Box>
          )}

          {/* Alignment Results */}
          {resultData.bam && (
            <Box sx={{ mb: 3 }}>
              <Typography variant="subtitle1" sx={{ fontWeight: 600, mb: 1 }}>
                Alignment Results
              </Typography>
              <Divider sx={{ mb: 2 }} />
              <Table size="small">
                {/* @ts-expect-error MUI TableBody accepts multiple children at runtime */}
                <TableBody>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 600 }}>BAM File</TableCell>
                    <TableCell sx={{ fontFamily: 'monospace' }}>{String(resultData.bam)}</TableCell>
                  </TableRow>
                  {resultData.stats &&
                    typeof resultData.stats === 'object' &&
                    Object.entries(resultData.stats as Record<string, unknown>).map(([key, value]) => (
                      <TableRow key={key}>
                        <TableCell sx={{ fontWeight: 600, textTransform: 'capitalize' }}>
                          {key.replace(/_/g, ' ')}
                        </TableCell>
                        <TableCell sx={{ whiteSpace: 'pre-wrap', fontFamily: key === 'flagstat' ? 'monospace' : 'inherit' }}>
                          {String(value)}
                        </TableCell>
                      </TableRow>
                    ))}
                </TableBody>
              </Table>
            </Box>
          )}

          {/* Variant Calling Results */}
          {resultData.vcf && (
            <Box sx={{ mb: 3 }}>
              <Typography variant="subtitle1" sx={{ fontWeight: 600, mb: 1 }}>
                Variant Calling Results
              </Typography>
              <Divider sx={{ mb: 2 }} />
              <Table size="small">
                {/* @ts-expect-error MUI TableBody accepts multiple children at runtime */}
                <TableBody>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 600 }}>VCF File</TableCell>
                    <TableCell sx={{ fontFamily: 'monospace' }}>{String(resultData.vcf)}</TableCell>
                  </TableRow>
                  {resultData.stats &&
                    typeof resultData.stats === 'object' &&
                    Object.entries(resultData.stats as Record<string, unknown>).map(([key, value]) => (
                      <TableRow key={key}>
                        <TableCell sx={{ fontWeight: 600, textTransform: 'capitalize' }}>
                          {key.replace(/_/g, ' ')}
                        </TableCell>
                        <TableCell>{String(value)}</TableCell>
                      </TableRow>
                    ))}
                </TableBody>
              </Table>
            </Box>
          )}

          {/* Full Pipeline Results */}
          {resultData.full_pipeline && typeof resultData.full_pipeline === 'object' && (
            <Box sx={{ mb: 3 }}>
              <Typography variant="subtitle1" sx={{ fontWeight: 600, mb: 1 }}>
                Pipeline Summary
              </Typography>
              <Divider sx={{ mb: 2 }} />
              <Alert severity="success">
                Full pipeline completed successfully. See individual sections above for detailed results.
              </Alert>
            </Box>
          )}

          {/* Download Button */}
          {job.result_path && (
            <Box sx={{ mt: 3, display: 'flex', justifyContent: 'flex-end' }}>
              <Button variant="contained" startIcon={<Download size={18} />} disabled>
                Download Results (Coming Soon)
              </Button>
            </Box>
          )}
        </Paper>
      )}

      {/* Waiting State */}
      {(job.status === 'queued' || job.status === 'pending') && (
        <Paper sx={{ p: 4, textAlign: 'center' }}>
          <Clock size={48} color="#F59E0B" />
          <Typography variant="h6" sx={{ mt: 2 }}>
            Job is waiting in queue
          </Typography>
          <Typography color="text.secondary">
            Your analysis will start soon. This page will update automatically.
          </Typography>
        </Paper>
      )}

      {/* Running State */}
      {job.status === 'running' && !resultData && (
        <Paper sx={{ p: 4, textAlign: 'center' }}>
          <PlayCircle size={48} color="#3B82F6" />
          <Typography variant="h6" sx={{ mt: 2 }}>
            Analysis in progress
          </Typography>
          <Typography color="text.secondary">
            {job.current_step || 'Processing your data...'}
          </Typography>
        </Paper>
      )}
    </Box>
  );
};

export default Results;
